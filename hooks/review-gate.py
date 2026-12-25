#!/usr/bin/env python3
"""Reconcile findings and enforce managed reviewer dispatch and readiness.
Legacy full-review checks are read-only. New tickets reserve through cycle.py.
"""
import hashlib
import json
import os
import re
import shlex
import sys
import subprocess
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import scopes
from project_context import config, config_path

TEMPLATE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "references", "prepush-prompt.md")
WAITS = scopes.WAITS
PROMPT_FILE = re.compile(r"""<\s*["']?([^"'\s]+)""")


def squash(text):
    return " ".join(text.split())


def ledger_root(path):
    """The directory holding .n2i-dev-cycle/progress.md above `path`, or None."""
    folder = os.path.abspath(path)
    if not os.path.isdir(folder):
        folder = os.path.dirname(folder)
    while True:
        if os.path.isfile(os.path.join(folder, ".n2i-dev-cycle", "progress.md")):
            return folder
        parent = os.path.dirname(folder)
        if parent == folder:
            return None
        folder = parent


def standing_checks():
    """The bullets under '## Standing checks' in the prompt template, whitespace collapsed."""
    try:
        text = Path(TEMPLATE).read_text()
    except OSError:
        return []
    section = text.split("## Standing checks", 1)[1:]
    if not section:
        return []
    bullets = []
    for line in section[0].split("\n## ", 1)[0].splitlines():
        if line.startswith("- "):
            bullets.append(line[2:])
        elif bullets and line.startswith(" "):
            bullets[-1] += " " + line
    return [squash(b) for b in bullets]


def codex_enabled(root):
    return config(config_path(root)).get("CODEX") in ("review", "plan+review")


def checklist_headings(root):
    """`### ` headings of the repo's REVIEW_CHECKLIST file. A named file that is missing is a heading
    no prompt can hold, so the gate stays shut until the config or the file is fixed."""
    name = config(config_path(root)).get("REVIEW_CHECKLIST")
    if not name:
        return []
    path = os.path.join(root, name)
    try:
        text = Path(path).read_text()
    except OSError:
        return ["REVIEW_CHECKLIST file not found: " + path]
    return [squash(line[4:]) for line in text.splitlines() if line.startswith("### ")]


def codex_prompt(use):
    """A `codex exec` command's text plus the prompt file it reads from stdin."""
    command = str((use.get("input") or {}).get("command", ""))
    match = PROMPT_FILE.search(command)
    if match:
        try:
            command += "\n" + Path(match.group(1)).expanduser().read_text()
        except OSError:
            pass
    return command


def missing_from_prompt(prompt, roots):
    """What a review prompt lacks; an empty list means it counts as the review."""
    delta = re.search(r"(?im)^\s*Round:\s*delta\b", prompt)
    batch = re.search(r"(?im)^\s*Findings to verify:[ \t]*F[0-9]+\b", prompt)
    prompt = squash(prompt)
    required = standing_checks()
    for root in sorted(roots):
        required += checklist_headings(root)
    missing = [item for item in required if item not in prompt]
    if delta and not batch:
        missing.append("finding IDs after 'Findings to verify:' for the delta")
    return missing


def scope_state(path, lines):
    return scopes.Scopes(lines, lambda name: report_file(path, name), report_rows)


def deferred_required(path):
    """(ID, ticket, due point, reason) of each Required finding whose last ledger line defers it."""
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return []
    waits = scopes.required_waits(lines)
    state = scope_state(path, lines)
    for key in state.invalid:
        if key not in state.modified:
            waits.pop(key, None)
    found = list(waits.values())
    for key, aliases in state.milestones.items():
        if key in waits:
            _, ticket, _, why = waits[key]
            found.extend((key, ticket, alias, why) for alias in aliases)
    found.extend((key, share["ticket"], share["due"], share["criterion"])
                 for key, share in state.external.items())
    return sorted(found)


def archives(path):
    return sorted((Path(path).parent / "archive").glob("progress.*.md"))


def waiting_findings(path):
    """Deferred Required findings of this ledger and of the archived ones beside it."""
    found = deferred_required(path)
    for old in archives(path) if Path(path).parent.name != "archive" else []:
        found += [(f"{key} in archive/{old.name}", *rest) for key, *rest in deferred_required(old)]
    return found


def same_point(a, b):
    return scopes.point(a) == scopes.point(b)


def same_ticket(a, b):
    """Compare ticket numbers across short references and issue URLs. A clash between repos blocks."""
    a, b = (re.sub(r".*?([0-9]+)/?$", r"\1", text.strip()) for text in (a, b))
    return a == b


def record_full_review(fields, number, reviews, fixed_at):
    """Count full reads by approved scope, including earlier reports in a shared ledger."""
    if len(fields) != 3 or not all(fields):
        return f"Invalid Full review on line {number}"
    _, scope, basis = fields
    history = reviews.setdefault(scope, [])
    prior = re.fullmatch(r"prior line ([1-9][0-9]*)", basis)
    material = re.fullmatch(r"material fix (F[0-9]+): \S.*", basis)
    if prior:
        source = int(prior.group(1))
        if source >= number or (history and source <= history[-1][0]):
            return f"Invalid prior review reference on line {number}"
        number = source
    elif material and len(history) == 1:
        key = material.group(1)
        if fixed_at.get(key, 0) <= history[0][0]:
            return f"{key} needs a verified fix since the first blind read"
    elif history or basis != "initial":
        if not basis.startswith("user approved ") or any(previous == basis for _, previous in history):
            return f"{scope}: full review needs fresh user approval on line {number}"
    history.append((number, basis))
    return ""


def record_origins(origins, event):
    # Unattributed feedback and any ID seen in code belong to the code budget.
    if event.get("action") == "report":
        for key in event.get("ids", []):
            if key not in origins or event["stage"] == "code":
                origins[key] = event["stage"]


VERDICTS = ("resolved", "partial", "open", "regressed", "unverified")


def report_file(path, name):
    state = Path(path).parent
    if state.name == "archive":
        state = state.parent
    file = state / name
    if (re.search(r"[|\r\n]", name) or Path(name).is_absolute() or ".." in Path(name).parts or file.is_symlink()
            or not file.resolve().is_relative_to(state.resolve()) or not file.is_file()):
        raise ValueError("Missing or unsafe report file: " + name)
    data = file.read_bytes()
    return data.decode(), hashlib.sha256(data).hexdigest()


def report_rows(text):
    """Accept explicit ID, verdict and evidence columns or an ID-led verdict line."""
    rows = {}
    for line in text.splitlines():
        clean = re.sub(r"\*\*(\w+)\*\*", r"\1", line.strip())
        match = (re.fullmatch(r"\|\s*(F\d+)\s*\|\s*(\w+)\s*\|\s*([^|]*\S)\s*\|", clean)
                 or re.fullmatch(r"(F\d+):\s*(\w+)\s+[-–—]\s+(\S.*)", clean))
        if match:
            key, verdict, proof = match.groups()
            if key in rows or verdict.lower() not in VERDICTS:
                raise ValueError(f"{key} has duplicate or unknown verdicts")
            if verdict.lower() == "resolved" and re.search(
                    r"\b(?:partial|unverified|regressed|unresolved|still open|not resolved)\b", proof, re.I):
                raise ValueError(f"{key} has conflicting evidence")
            rows[key] = verdict.lower()
        elif re.match(r"\|\s*F\d+\s*\||F\d+:", clean):
            raise ValueError("Ambiguous verdict for " + re.search(r"F\d+", clean)[0])
    return rows


def later_evidence(path, report, key):
    if key in report["ids"] or key in report.get("verdicts", {}) or key in report.get("observations", {}):
        return True
    body = report["evidence"]
    if "sha256" in report or body.endswith((".md", ".txt")):
        body, _ = report_file(path, body)
    return re.search(rf"\b{key}\b", body)


def reconciliation(path, lines, sources):
    """Derive receipts solely from existing registrations and their original files."""
    if not isinstance(sources, dict) or not sources:
        raise ValueError("Supply finding IDs mapped to verification tokens")
    events = [(i, json.loads(line.partition("|")[2])) for i, line in enumerate(lines, 1)
              if line.startswith("Cycle | ")]
    records, additions = {}, []
    for key, token in sorted(sources.items()):
        if not re.fullmatch(r"F\d+", key) or not re.fullmatch(r"[a-f0-9]{32}", token):
            raise ValueError("Invalid finding ID or reviewer token")
        trail = [(i, e) for i, e in events if e.get("token") == token]
        if [e["action"] for _, e in trail] not in (["reserve", "use", "report"],
                                                  ["reserve", "use", "retry", "use", "report"]):
            raise ValueError(f"{key} needs one consumed verification reservation")
        reserved, slot = trail[0]
        reported, report = trail[-1]
        batch = slot["batch"]
        batches = [(i, e) for i, e in events if e["action"] == "batch" and e["batch"] == batch]
        if not batch or len(batches) != 1 or batches[0][0] >= reserved:
            raise ValueError(f"{key} needs one prior frozen batch")
        frozen, original = batches[0]
        if (slot["role"] != "verify" or slot["stage"] not in ("plan", "code") or original["stage"] != slot["stage"]
                or not re.fullmatch(r"[a-f0-9]{64}", slot["snapshot"])
                or (slot["stage"] == "code" and slot["snapshot"] == original["snapshot"])
                or (slot["stage"] == "plan" and not re.fullmatch(r"[a-f0-9]{64}", slot.get("plan_digest", "")))
                or any(report.get(k) != v for k, v in slot.items() if k != "action")
                or not original["cases"] or set(original["cases"]) != set(report["verdicts"])
                or set(report["proof"]) != set(report["verdicts"]) or key in report["verdicts"]
                or key in report["ids"] or report.get("inventory_checked")
                or any(key in e.get("records", {}) for _, e in events if e["action"] == "reconcile")):
            raise ValueError(f"{key} needs an omitted verdict from the original frozen verification")
        name = report["evidence"]
        text, sha = report_file(path, name)
        rows = report_rows(text)
        if (report.get("sha256", sha) != sha or rows.get(key) != "resolved"
                or any(rows.get(k) != v for k, v in report["verdicts"].items())
                or len(re.findall(rf"\b{key}\b", text)) != 1
                or sum(e.get("evidence") == name for _, e in events if e["action"] == "report") != 1):
            raise ValueError(f"{key} needs one unambiguous RESOLVED row in {name}")
        history = [(i, line) for i, line in enumerate(lines, 1)
                   if re.match(rf"^\s*Finding {key}\s*\|", line)]
        fixed = f"Finding {key} | fixed | {name} row {key} | verified by {token} @ {slot['snapshot']}"
        existing = history and history[-1][1] == fixed
        if existing:
            number, _ = history.pop()
            if number <= reported:
                raise ValueError(f"{key} fixed before its report")
        else:
            number = len(lines) + 2 + len(additions)
            additions.append(fixed)
        if history and history[-1][1].split("|")[1].strip() == "selected":
            if history.pop()[0] >= frozen:
                raise ValueError(f"{key} selected after freeze")
        if (not history or history[-1][0] >= frozen
                or history[-1][1].split("|")[1].strip() != "open"):
            raise ValueError(f"{key} needs the same opening and exact report reference")
        for i, later in events:
            if i <= reported or later["action"] != "report":
                continue
            if later_evidence(path, later, key):
                raise ValueError(f"{key} has later review evidence on line {i}")
        records[key] = dict(opening=history[-1][0], fixed=number, report=reported, batch=batch,
                            token=token, snapshot=slot["snapshot"], evidence=name, sha256=sha)
    digest = hashlib.sha256(json.dumps([lines, records], sort_keys=True).encode()).hexdigest()
    return dict(records=records, digest=digest), additions


def check_findings(path, *, archive=False, review=None, lines=None, due=(), closing=(), preview=False, focus=None):
    """Reconcile all review rounds in one ticket's append-only progress ledger."""
    try:
        if lines is None:
            lines = Path(path).read_text(encoding="utf-8").splitlines()
        scope = scope_state(path, lines)
    except (OSError, AttributeError, ValueError, KeyError, IndexError, TypeError) as error:
        return str(error)

    if review is not None:
        lines.append(review)

    if archive:
        marker = re.fullmatch(r"Phase 9: completed (\d{4}-\d{2}-\d{2}) \| .+", lines[-1] if lines else "")
        if not marker:
            return "Missing completion date"
        try:
            completed = date.fromisoformat(marker.group(1))
        except ValueError:
            return "Invalid completion date"
        today = datetime.now(timezone.utc).astimezone().date()
        if completed >= today - timedelta(days=90):
            return "Within retention period"

    inventory = set(scope.inventory)
    recorded = False
    findings = {}
    blockers = set()
    critical = set()
    current = set()
    managed = False
    reviews = {}
    fixed_at = {}
    origins, openings, frozen, receipts = {}, {}, {}, {}
    batches, reports = set(), set()
    missing, reconciled, approvals = {}, set(), set()
    for number, line in enumerate(lines, 1):
        fields = [part.strip() for part in line.strip().split("|")]
        label = fields[0]
        if label == "Cycle":
            managed = True
            try:
                event = json.loads(line.partition("|")[2])
                record_origins(origins, event)
                if event["action"] == "reconcile":
                    sources = {k: v["token"] for k, v in event["records"].items()}
                    expected, additions = reconciliation(path, lines[:number - 1], sources)
                    if (not event["approval"].strip() or event["approval"] in approvals or not event["reason"].strip()
                            or any(event[k] != v for k, v in expected.items())
                            or lines[number:number + len(additions)] != additions):
                        return f"Invalid reconciliation on line {number}"
                    for key, record in expected["records"].items():
                        if record["fixed"] < number:
                            if missing.pop(record["fixed"], None) != key:
                                return f"{key} has no missing receipt"
                        else:
                            receipts[key] = (f"{record['evidence']} row {key}",
                                             f"verified by {record['token']} @ {record['snapshot']}")
                        reconciled.add(key)
                if event.get("approval"):
                    approvals.add(event["approval"])
                if event["action"] == "report":
                    if "sha256" in event and report_file(path, event["evidence"])[1] != event["sha256"]:
                        return f"Changed verification evidence on line {number}"
                    for key in reconciled:
                        if later_evidence(path, event, key):
                            return f"{key} has later review evidence on line {number}"
                if event["action"] == "batch":
                    if event["batch"] in batches:
                        return f"Duplicate batch on line {number}"
                    batches.add(event["batch"])
                    mixed = event.get("origins", {})
                    if "origins" in event and (event["stage"] != "code" or set(mixed) != set(event["cases"])
                                               or set(mixed.values()) != {"plan", "code"}):
                        return f"Invalid implementation batch on line {number}"
                    for key in event["cases"]:
                        if (findings.get(key) in ("open", "selected")
                                and origins.get(key, "code") == mixed.get(key, event["stage"])):
                            frozen[key] = (event["stage"], event["batch"])
                elif event["action"] == "report" and event["role"] == "verify":
                    if event["token"] in reports:
                        return f"Duplicate verification on line {number}"
                    reports.add(event["token"])
                    for key, verdict in event["verdicts"].items():
                        if frozen.get(key) != (event["stage"], event["batch"]):
                            return f"{key} verification outside its frozen batch"
                        if verdict == "resolved":
                            receipts[key] = (event["proof"][key].strip(),
                                             f"verified by {event['token']} @ {event['snapshot']}")
            except (AttributeError, IndexError, KeyError, OSError, TypeError, ValueError) as exc:
                return f"Invalid cycle event on line {number}: {exc}"
            continue
        if label == "Full review":
            error = record_full_review(fields, number, reviews, fixed_at)
            if error:
                return error
            continue
        if label == "Review IDs":
            if len(fields) != 2 or not fields[1]:
                return f"Invalid Review IDs on line {number}"
            recorded = True
            if fields[1] != "none":
                inventory.update(fields[1].split())
            continue
        if (archive and label.startswith("Finding ")
                and ("|" not in line or not re.fullmatch(r"Finding F[0-9]+", label))):
            return f"Unrecognized finding on line {number}"
        if not label.startswith("Finding F") or "|" not in line:
            continue
        key = label.split()[-1]
        if not re.fullmatch(r"F[0-9]+", key) or len(fields) != 4 or not all(fields):
            return f"Invalid {label} on line {number}"
        _, state, basis, evidence = fields
        if state == "open":
            origins.setdefault(key, "code")
            if findings.get(key) == "selected" and basis in ("Optional", "Nit", "FYI"):
                continue
            if findings.get(key) == "open" and openings.get(key) == (basis, evidence):
                continue
            reconciled.discard(key)
            openings[key] = (basis, evidence)
            fixed_at.pop(key, None)
            if basis not in ("Critical", "Required", "Nit", "Optional", "FYI"):
                return f"{key} needs a severity"
            if basis in ("Critical", "Required"):
                blockers.add(key)
            if basis == "Required":
                if evidence.startswith("current:"):
                    current.add(key)
                elif managed and not evidence.startswith(("later:", "external:")):
                    return f"{key} needs current:, later: or external: origin"
            if basis == "Critical":
                critical.add(key)
        elif findings.get(key) not in ("open", "noted", "selected"):
            return f"{key} needs an open entry before disposition"
        elif key in critical and state in ("accepted", "deferred"):
            return f"{key} is Critical: only a verified fix or a disproof closes it"
        elif key in current and state in ("accepted", "deferred"):
            if state != "deferred" or scope.invalid.get(key) != number:
                return f"{key} belongs to the current change"
            if not WAITS.fullmatch(basis) or not evidence.startswith(f"user approved {key} "):
                return f"Invalid historical deferral for {key}"
            continue
        elif state in ("selected", "noted"):
            if key in blockers or findings[key] == "selected":
                return f"{key} cannot be treated as advisory"
            if state == "selected" and not basis.startswith(f"user approved {key} "):
                return f"{key} selection needs approval by ID"
        elif state == "fixed":
            if not re.fullmatch(r"verified by (?!self @|author @).+ @ .+", evidence, re.IGNORECASE):
                return f"{key} needs independent verification at the reviewed revision"
            if managed and receipts.get(key) != (basis, evidence):
                missing[number] = key
            fixed_at[key] = number
        elif state == "accepted":
            named = f"user approved {key} " if key in blockers else "user approved "
            if not basis.startswith(named):
                return f"{key} needs '{named}<decision reference>'"
        elif state == "deferred":
            if key in blockers:
                if not WAITS.fullmatch(basis) or not evidence.startswith(f"user approved {key} "):
                    return (f"{key} is Required: defer it only as 'ticket <ID>, due <point>: <reason>"
                            f" | user approved {key} <decision reference>'")
            elif not basis.startswith("ticket ") or not evidence.startswith("user approved "):
                return f"{key} needs a ticket and user approval"
        elif state != "rejected":
            return f"Unknown disposition for {key} on line {number}"
        if state in ("fixed", "accepted", "deferred", "rejected"):
            origins.pop(key, None)
        frozen.pop(key, None)
        receipts.pop(key, None)
        findings[key] = state

    if review is not None:
        return "Use cycle.py reserve on managed tickets" if managed else ""
    if not recorded and not preview:
        return "Missing Review IDs inventory"
    unresolved = inventory.symmetric_difference(findings)
    if scope.deadlines is not None and not preview:
        known = scope.known_points()
        if Path(path).parent.name != "archive":
            unknown = [p for p in due if scopes.point(p) not in known]
            if unknown:
                return "Undeclared deadline: " + ", ".join(sorted(unknown))
        for key, (_, _, when, _) in scopes.required_waits(lines).items():
            if key not in scope.invalid and scopes.point(when) not in known:
                return "Undeclared finding deadline: " + key
    planned = scope.owners.keys() - scope.modified
    unresolved.update(key for key, state in findings.items()
                      if state == "selected" or (state == "open" and key in blockers and key not in planned))
    if focus in scope.sealed and scope.active and scope.piece != focus and scope.piece not in scope.merged:
        later = scope.order.index(focus) < scope.order.index(scope.piece)
        if later and all(scopes.point(p) != scopes.point(scope.piece) for p in due):
            for key in scope.local_findings:
                if (scope.local_findings[key] == scope.piece and key in current and key not in critical
                        and findings.get(key) == "open" and openings[key][0] == "Required"
                        and key in inventory and key not in planned):
                    unresolved.discard(key)
    points = [*due]
    if scope.piece:
        points.append(focus or scope.piece)
        if not preview:
            unresolved.update(scope.due(points))
            unresolved.update(scope.moved_due(due))
        if closing or archive or lines[-1].startswith("Phase 9: completed "):
            unresolved.update(scope.due(scope.order))
            unresolved.update(set(scope.order) - scope.merged.keys())
            unresolved.update(scope.external)
    if not preview and (points or closing):
        try:
            unresolved.update(name for name, ticket, when, _ in waiting_findings(path)
                              if any(same_point(when, p) for p in points)
                              or any(same_ticket(ticket, value) for value in closing))
        except (ValueError, KeyError, TypeError, AttributeError, OSError, IndexError) as exc:
            return str(exc) or "Invalid scope history"
    if archive:
        unresolved.update(key for key, state in findings.items()
                          if state in ("open", "deferred") and key not in planned)
    errors = []
    if missing:
        errors.append("Missing independent verification receipts: " + ", ".join(
            f"{key} (line {n})" for n, key in missing.items()))
    if unresolved:
        errors.append("Missing or unresolved findings: " + ", ".join(sorted(unresolved)))
    return "\n".join(errors)


def check_ledgers(path, *, due=(), closing=(), focus=None):
    """Check this ledger, and each archived one beside it that has deferred a finding."""
    errors = [check_findings(path, due=due, closing=closing, focus=focus)]
    for old in archives(path):
        try:
            holds_deferral = re.search(rb'\|\s*deferred\s*\||"external"\s*:', old.read_bytes())
        except OSError as error:
            errors.append(str(error))
            continue
        error = check_findings(old, due=due) if holds_deferral else ""
        if error:
            errors.append(f"archive/{old.name}: {error}")
    return "\n".join(filter(None, errors))


def retention_report(state):
    """List candidates only. Never modify lessons, ledgers or the shared skill."""
    if not state.is_dir() or state.is_symlink():
        sys.exit("Expected a local .n2i-dev-cycle directory")
    lessons = state / "instincts.md"
    count = 0
    if lessons.is_file() and not lessons.is_symlink():
        with lessons.open(encoding="utf-8") as stream:
            count = sum(line.startswith("## ") for line in stream)
    archive = state / "archive"
    candidates = []
    if archive.is_dir() and not archive.is_symlink():
        for path in sorted(archive.glob("progress.*.md")):
            if path.is_symlink() or not path.is_file():
                continue
            if not check_findings(path, archive=True):
                candidates.append(path.name)
    return {"lesson_count": count, "consolidation_due": count > 50, "cleanup_candidates": candidates}


def tool_uses_this_turn(events):
    """Current-turn calls, excluding only those with a matching explicit failure."""
    uses = []
    failed = set()
    for e in reversed(events):
        content = (e.get("message", {}) or {}).get("content", [])
        if e.get("type") == "user":
            is_result = isinstance(content, list) and any(
                isinstance(b, dict) and b.get("type") == "tool_result" for b in content
            )
            if not is_result:
                break
            failed.update(b["tool_use_id"] for b in content if isinstance(b, dict)
                          and b.get("type") == "tool_result" and b.get("is_error") is True
                          and b.get("tool_use_id"))
        if e.get("type") == "assistant" and isinstance(content, list):
            uses.extend(b for b in reversed(content) if isinstance(b, dict)
                        and b.get("type") == "tool_use" and b.get("id") not in failed)
    uses.reverse()
    return uses


def turn_roots(events, cwd):
    roots = {ledger_root(cwd)}
    for block in tool_uses_this_turn(events):
        if block.get("name") in ("Edit", "Write", "NotebookEdit"):
            args = block.get("input") or {}
            path = args.get("file_path") or args.get("notebook_path")
            if path:
                roots.add(ledger_root(os.path.join(cwd, path)))
    return sorted(roots - {None})


def handover(events):
    """The text of a handover message that ends the turn, or an empty string."""
    for event in reversed(events):
        if event.get("type") == "user":
            return ""
        if event.get("type") == "assistant":
            content = event.get("message", {}).get("content", [])
            for block in reversed(content):
                if isinstance(block, dict) and block.get("type") == "text":
                    text = block.get("text", "")
                    return text if re.search(r"(?im)^[#* ]*Review(?:\*\*)?[:\n]", text) else ""
    return ""


def commands(text):
    """The words of each simple command, so quoted text does not read as a command."""
    lex = shlex.shlex(text.replace("\\\n", ""), posix=True, punctuation_chars="();<>|&\n`")
    lex.whitespace, lex.whitespace_split, lex.commenters = " \t\r", True, ""
    words = []
    for word in lex:
        if set(word) <= set("();<>|&\n`"):
            yield words
            words = []
        else:
            words.append(word)
    yield words


def subcommand(words, valued):
    """The words from the first one that is neither an option nor an option's value."""
    index = 0
    while index < len(words) and words[index].startswith("-"):
        index += 2 if words[index] in valued else 1
    return words[index:]


def gated(text):
    """Which of 'publish', 'codex' and 'agy' a shell command runs."""
    found = set()
    try:
        parsed = list(commands(text))
    except ValueError:
        # Unreadable quoting: match the text anywhere rather than let it through.
        patterns = (("publish", r"\bgit\b.*\bpush\b|\b(?:gh pr|glab mr)\s+create\b"),
                    ("codex", r"\bcodex\s+exec\b"), ("agy", r"agy-review\.sh "))
        return {kind for kind, pattern in patterns if re.search(pattern, text)}
    for words in parsed:
        names = [os.path.basename(word) for word in words]
        # These take a command as one quoted word.
        shell = any(name in ("sh", "bash", "zsh", "eval", "su", "ssh", "watch", "foreach") for name in names)
        for index, (word, name) in enumerate(zip(words, names)):
            rest = words[index + 1:]
            if "$(" in word or "`" in word or (shell and " " in word):
                found |= gated(word.replace("$(", ";").replace("`", ";").replace(")", ";"))
            elif name == "git":
                if subcommand(rest, ("-C", "-c", "--git-dir", "--work-tree", "--namespace"))[:1] == ["push"]:
                    found.add("publish")
            elif name in ("gh", "glab"):
                args = subcommand(rest, ("-R", "--repo"))
                if args[:1] == [{"gh": "pr", "glab": "mr"}[name]] and \
                        subcommand(args[1:], ("-R", "--repo"))[:1] in (["create"], ["new"]):
                    found.add("publish")
            elif name == "codex" and "exec" in rest:
                found.add("codex")
            elif name == "agy-review.sh" and (index == 0 or names[index - 1] in ("sh", "bash", "zsh")
                                              or "=" in words[index - 1]):
                found.add("agy")
    return found


def completed(path):
    lines = path.read_text(errors="replace").strip().splitlines()
    if not lines or not lines[-1].startswith("Phase 9: completed "):
        return False
    try:
        return not scope_state(path, lines).piece or not check_findings(path)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError):
        return False


def before_tool(data):
    import cycle
    tool = data.get("tool_name")
    inp = data.get("tool_input", {})
    root = ledger_root(data.get("cwd") or os.getcwd())
    if not root:
        return
    path = Path(root) / ".n2i-dev-cycle/progress.md"
    if completed(path):
        return
    command = inp.get("command", "")
    prompt = inp.get("prompt", "")
    if tool == "Bash":
        if cycle.PUSH["preview"](command):
            return
        kinds = gated(command)
        if "publish" in kinds:
            match = re.search(r"\s+# Cycle-Publish: ([a-f0-9]+)\s*$", command)
            if not match:
                raise ValueError("Confirm publication and reserve the exact command with cycle.py publish")
            cycle.transition(path, "ship", dict(token=match[1], command=command[:match.start()]), hook=True)
            return
        if "codex" in kinds:
            if not codex_enabled(root):
                raise ValueError("External Codex review is off")
            prompt = codex_prompt({"input": inp})
        elif "agy" in kinds:
            if config(config_path(root)).get("AGY") not in ("review", "plan+review"):
                raise ValueError("External AGY review is off")
            prompt = command
        else:
            return
    elif inp.get("subagent_type") not in ("n2i-prepush-reviewer", "n2i-doubter") and "Cycle-Review:" not in prompt:
        return
    match = re.search(r"Cycle-Review: ([a-f0-9]{32})\b", prompt)
    if not match:
        raise ValueError("Reserve the review before dispatch")
    status = cycle.transition(path, "status", {})
    slot = next((s for s in status["pending"] if s["token"] == match[1]), None)
    if not slot:
        raise ValueError("Missing review reservation")
    if (slot["role"] == "opinion") != ("agy" in gated(command)):
        raise ValueError("Wrong reviewer role")
    if slot["role"] != "opinion" and not re.search(rf"(?m)^Role: {slot['role']}\b", prompt):
        raise ValueError("Prompt role does not match reservation")
    if slot["stage"] == "code" and slot["role"] != "opinion":
        missing = missing_from_prompt(prompt, {root})
        if missing:
            raise ValueError("Missing checks: " + ", ".join(missing))
    if slot["role"] == "verify":
        batch = cycle.transition(path, "status", {"stage": slot["stage"]})["batch"]
        ids = re.search(r"(?im)^Findings to verify:\s*([^\n]+)", prompt)
        if not ids or set(re.findall(r"\bF\d+\b", ids[1])) != set(batch["cases"]) or not re.search(r"(?im)^Round: delta", prompt):
            raise ValueError("Use only the frozen IDs and delta")
    if slot["role"] == "gap" and slot.get("version") == 3:
        rounds = re.findall(r"(?im)^Round:[ \t]*(\w+)", prompt)
        if rounds != ["gap"]:
            raise ValueError("A focused review needs one gap round")
    use = dict(token=match[1])
    if "brief" in slot:
        blocks = re.findall(r"(?im)^Review criteria: (.+)$", prompt)
        if len(blocks) != 1 or json.loads(blocks[0]) != slot["brief"]:
            raise ValueError("Supply the exact frozen review criteria")
        use["brief"] = slot["brief"]
    cycle.transition(path, "use", use)


def main():
    data = json.load(sys.stdin)
    if data.get("hook_event_name") == "PreToolUse" or data.get("tool_name"):
        try:
            before_tool(data)
        except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                             "permissionDecision": "deny", "permissionDecisionReason": str(exc)}}))
        return
    if data.get("stop_hook_active") or not data.get("transcript_path"):
        return
    try:
        lines = Path(data["transcript_path"]).read_text(errors="replace").splitlines()
    except OSError:
        return
    events = []
    for line in lines:
        try:
            events.append(json.loads(line))
        except ValueError:
            pass
    if not any("n2i-dev-cycle" in json.dumps(e) for e in events):
        return
    report = handover(events)
    if not report or re.search(r"(?im)^Review:\s*(blocked|in progress)\b", report):
        return
    for root in turn_roots(events, data.get("cwd") or os.getcwd()):
        ledger = Path(root) / ".n2i-dev-cycle/progress.md"
        try:
            error = check_ledgers(ledger)
            if not error:
                import cycle
                if cycle.read_events(ledger.read_text()):
                    cycle.transition(ledger, "ready", {}, hook=True)
                unnamed = [name for name, *_ in waiting_findings(ledger)
                           if not re.search(rf"\b{name.split()[0]}\b", report) or name.split("/")[-1] not in report]
                if unnamed:
                    error = "The handover does not list deferred Required findings: " + ", ".join(unnamed)
        except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
            error = str(exc)
        if error:
            print(json.dumps({"decision": "block", "reason": f"{root}: {error}"}))
            return


if __name__ == "__main__":
    if sys.argv[1:2] == ["--check-full-review"]:
        if len(sys.argv) != 5 or any(not arg.strip() or re.search(r"[|\r\n]", arg) for arg in sys.argv[3:]):
            sys.exit("Usage: --check-full-review PATH SCOPE BASIS")
        # Older ledgers allowed one extra read for a material fix.
        if sys.argv[4].strip().startswith(("prior ", "material fix ")):
            sys.exit("Historical records only. Another full review needs fresh user approval.")
        entry = f"Full review | {sys.argv[3].strip()} | {sys.argv[4].strip()}"
        error = check_findings(sys.argv[2], review=entry)
        if error:
            sys.exit(error)
        print(entry)
        sys.exit(0)
    if len(sys.argv) == 3 and sys.argv[1] == "--retention-report":
        print(json.dumps(retention_report(Path(sys.argv[2]))))
        sys.exit(0)
    if len(sys.argv) > 1 and sys.argv[1] == "--check-findings":
        options = sys.argv[3:]
        if (len(sys.argv) < 3 or len(options) % 2 or not all(value.strip() for value in options)
                or not set(options[::2]) <= {"--due", "--closing"}):
            sys.exit("Usage: --check-findings PATH [--due POINT]... [--closing TICKET]...")
        chosen = list(zip(options[::2], options[1::2]))
        try:
            waiting = waiting_findings(sys.argv[2])
        except (ValueError, KeyError, TypeError, AttributeError, OSError, IndexError) as exc:
            sys.exit(str(exc) or "Invalid scope history")
        error = check_ledgers(sys.argv[2], due=[v for k, v in chosen if k == "--due"],
                              closing=[v for k, v in chosen if k == "--closing"])
        if not error and waiting:
            print("Deferred Required findings:\n" + "\n".join(
                f"{name} (ticket {ticket}, due {point}): {why}" for name, ticket, point, why in waiting))
        sys.exit(error or 0)
    main()
