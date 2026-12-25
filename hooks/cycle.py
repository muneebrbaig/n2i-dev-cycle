#!/usr/bin/env python3
"""Shared review and validation policy. Run in the target repository root."""
import fcntl
import hashlib
import json
import os
import re
import runpy
import secrets
import subprocess
import sys
from pathlib import Path

import scopes
from project_context import config, config_path, project_root

GATE = runpy.run_path(str(Path(__file__).with_name("review-gate.py")))
PUSH = runpy.run_path(str(Path(__file__).with_name("pre-push-secret-scan.py")))
scan_secrets = PUSH["check"]
PREFIX = "Cycle | "
RISKS = ("trivial", "low", "standard", "high", "architectural")
PLAN = ("high", "architectural")
LEGACY = re.compile(r"^(Full review|Review IDs|Finding F|Phase [5789]:|Phase 3: .*?(review|doubt))", re.M)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def required(data, *keys):
    for key in keys:
        require(isinstance(data.get(key), str) and data[key].strip(), "Missing " + key)


def check_ids(label, expected, actual):
    missing, extra = set(expected) - set(actual), set(actual) - set(expected)
    require(not missing and not extra,
            f"{label} mismatch: missing {sorted(missing)}, extra {sorted(extra)}. Check frozen IDs and report rows.")


def git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root)


def revision(root, base):
    return git(root, "rev-parse", "--verify", "--end-of-options", base + "^{commit}").decode().strip()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def fork_point(root, base):
    """Where this work left the base, so the base moving on does not stale the evidence."""
    sha = revision(root, base)
    found = subprocess.run(["git", "merge-base", sha, "HEAD"], cwd=root, capture_output=True)
    return sha if found.returncode else found.stdout.decode().strip()


def validation_key(tree, check, env=True):
    if not env:
        return digest([tree, check])
    if "env_keys" in check:
        keys = set(check["env_keys"]) | {"PATH", "LANG", "LC_ALL", "TZ", "HOME"}
    else:
        keys = {k for k in os.environ
                if k not in ("_", "SHLVL", "OLDPWD", "PWD", "TERM_SESSION_ID", "TMPDIR")
                and not k.startswith(("CLAUDE", "CODEX_THREAD"))}
    return digest([tree, check, {k: os.getenv(k) for k in keys}])


def snapshot(root, start, check=None, candidate=None, env=True):
    """Default to all product inputs. A declared dependency set can narrow a single check."""
    if candidate and check and not check.get("inputs") and not check.get("extra"):
        return validation_key(candidate, check, env)
    paths = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard").decode().split("\0")
    inputs = (check or {}).get("inputs", [])
    files = {name for name in paths if name and not name.startswith(".n2i-dev-cycle/")
             and (not inputs or any(name == p or name.startswith(p.rstrip("/") + "/") for p in inputs))}
    settings_path = config_path(root)
    files.add(str(settings_path.relative_to(root)))
    files.update((check or {}).get("extra", []))
    settings = config(settings_path)
    files.update(settings.get("REVIEW_READ", "").split())
    if settings.get("REVIEW_CHECKLIST"):
        files.add(settings["REVIEW_CHECKLIST"])
    content = []
    for name in sorted(files):
        path = root / name
        if path.is_symlink():
            value = ["link", os.readlink(path)]
        elif path.is_dir():
            require(not git(path, "status", "--porcelain"), "Dirty dependency " + name)
            value = ["submodule", revision(path, "HEAD")]
        elif path.is_file():
            h = hashlib.sha256()
            with path.open("rb") as f:
                for chunk in iter(lambda: f.read(1048576), b""):
                    h.update(chunk)
            value = [path.stat().st_mode, h.hexdigest()]
        else:
            # A deletion reads the same before and after it is staged or committed.
            continue
        content.append((name, value))
    tree = digest([fork_point(root, start["base"]), content])
    return validation_key(tree, check, env) if check else tree


def read_events(text):
    events = [json.loads(line[len(PREFIX):]) for line in text.splitlines() if line.startswith(PREFIX)]
    require(all(isinstance(e, dict) and e.get("action") for e in events), "Invalid cycle history")
    return events


def findings(text):
    states, blockers, origins = {}, set(), {}
    for line in text.splitlines():
        if line.startswith(PREFIX):
            GATE["record_origins"](origins, json.loads(line[len(PREFIX):]))
            continue
        fields = [s.strip() for s in line.split("|")]
        if len(fields) == 4 and re.fullmatch(r"Finding F\d+", fields[0]):
            key = fields[0].split()[1]
            origins.setdefault(key, "code")
            if states.get(key) == "selected" and fields[1] == "open" and fields[2] in ("Optional", "Nit", "FYI"):
                continue
            states[key] = fields[1]
            if fields[1] in ("fixed", "accepted", "deferred", "rejected"):
                origins.pop(key, None)
            if fields[1] == "open" and fields[2] in ("Critical", "Required"):
                blockers.add(key)
    advisory = {k for k, v in states.items() if k not in blockers and v in ("open", "noted", "deferred")}
    active = {k: origins[k] for k, v in states.items() if v == "selected" or (v == "open" and k in blockers)}
    return active, advisory


def filtered_suite(check):
    """Recognize explicit test selection in common runners. Inspect custom wrappers separately."""
    if check["kind"] != "suite":
        return False
    argv = check["argv"]
    # Leading pnpm filters choose workspaces. Preserve filters passed to the test runner.
    if Path(argv[0]).name == "pnpm":
        i = 1
        while i < len(argv) and argv[i].partition("=")[0] == "--filter":
            i += 1 if "=" in argv[i] else 2
        if i < len(argv) and argv[i] in ("test", "run", "exec"):
            argv = argv[i:]
    names = [Path(arg).name for arg in argv]
    flags = {"--filter", "--testnamepattern", "--test-name-pattern", "--testpathpattern",
             "--testpathpatterns", "--runtestsbypath", "--include", "--exclude", "--grep",
             "--match", "--tests", "--test-filter", "--testcasefilter", "--deselect",
             "--last-failed", "--lf", "--only-failures", "-k", "-run", "-test.run"}
    if any(arg.partition("=")[0].lower() in flags or "::" in arg for arg in argv):
        return True
    if "unittest" in names:
        args = argv[names.index("unittest") + 1:]
        if "discover" in args:
            options = iter(args)
            for arg in options:
                if arg in ("-p", "--pattern"):
                    pattern = next(options, None)
                elif arg.startswith(("-p", "--pattern=")):
                    pattern = arg.split("=", 1)[1] if "=" in arg else arg[2:]
                else:
                    continue
                if pattern != "test*.py":
                    return True
            return False
        return any(not arg.startswith("-") for arg in args)
    if "-t" in argv or any(re.search(r"\.(spec|test)\.[cm]?[jt]sx?$", arg) for arg in argv):
        return True
    if "pytest" in names or "py.test" in names:
        runner = next(i for i, name in enumerate(names) if name in ("pytest", "py.test"))
        return any(re.match(r"^-[km]|.*\.py$", arg) for arg in argv[runner + 1:])
    if names[:2] == ["cargo", "test"]:
        args = iter(argv[2:])
        for arg in args:
            if arg in ("--target", "--profile", "--features", "--jobs", "-j", "--manifest-path"):
                next(args, None)
            elif not arg.startswith("-") or arg in ("--test", "--lib", "--bin", "-p", "--package"):
                return True
    return False


def legacy_coverage(text, covered):
    reads = re.findall(r"^(?:Full review\b.*|Phase 5: .*?(?:review|independent read|blind read).*)$", text, re.M | re.I)
    # A skipped extra read must not erase a completed review on the same line.
    skipped = re.compile(r"\b(?:(?:review|read)[: -]+skip(?:ped)?|skip(?:ped)? (?:\w+ )?(?:review|read))\b", re.I)
    if reads and all(line.lower().startswith("phase 5:") and skipped.search(line)
                     and not re.search(r"\b(?:review|independent read|blind read)\b", skipped.sub("", line), re.I)
                     for line in reads):
        require("code" not in covered, "A skipped review provides no coverage")
    elif reads or re.search(r"^Phase 8:", text, re.M):
        require("code" in covered, "Recover prior review or resolve uncovered changes")


def routes(risk, settings):
    codex = settings.get("CODEX", "off")
    agy = settings.get("AGY", "off")
    require(all(v in ("off", "review", "plan+review") for v in (codex, agy)), "Invalid reviewer mode")
    roles = {"plan": [], "code": []}
    if risk in PLAN:
        roles["plan"].append("contract")
        if codex == "plan+review":
            roles["plan"].append("execution")
    if risk in PLAN or risk == "standard":
        roles["code"].append("contract")
        if risk in PLAN:
            roles["code"].append("execution")
    for stage in roles:
        if roles[stage] and (agy == "plan+review" or (stage == "code" and agy == "review")):
            roles[stage].append("opinion")
    return roles


def execute(check, cwd):
    return subprocess.run(check["argv"], cwd=cwd, stdout=sys.stderr).returncode


def transition(path, action, args, hook=False):
    """Serialize reservations and state changes on the existing ticket ledger.
    A hook runs in another environment than the checks did, so it compares content only."""
    if action != "run":
        return apply(path, action, args, hook)
    # One lock per check: the ledger stays free while it runs.
    with (path.parent / f"run-{digest(args.get('name'))[:16]}.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return apply(path, action, args, hook)


def apply(path, action, args, hook):
    root = path.parent.parent
    with path.open("r+", encoding="utf-8") as ledger:
        fcntl.flock(ledger, fcntl.LOCK_EX)
        text = ledger.read()
        events = read_events(text)
        if events:
            require(events[0].get("ticket") == digest(text.splitlines()[0]), "Ledger belongs to another ticket")

        lines = text.splitlines()
        state = GATE["scope_state"](path, lines)
        ticket_events = events
        changes = ("revise-scopes", "resolve-external", "declare-deadlines", "credit-report", "supplement")
        require(isinstance(args.get("due", []), list) and all(scopes.present(p) for p in args.get("due", [])),
                "Supply due points as a list")
        if state.piece:
            events = [e for e in ticket_events if state.local(e)]
            if "piece" in args and action not in ("activate", "merged"):
                require(args["piece"] == state.piece, "Wrong active PR")
            if action not in ("status", "activate", "merged", "scopes", *changes):
                require(state.active, "Activate an approved PR first")

        def append(event, lines=()):
            if state.piece and event["action"] not in ("activate", "merged", *changes):
                event["piece"] = state.piece
            ledger.seek(0, 2)
            if text and not text.endswith("\n"):
                ledger.write("\n")
            ledger.write(PREFIX + json.dumps(event, sort_keys=True) + "\n")
            for line in lines:
                ledger.write(line + "\n")
            ledger.flush()
            os.fsync(ledger.fileno())
            return event

        if action in ("start", "amend"):
            if action == "start":
                require(not events and text.startswith("# "), "Resume the existing scope")
            else:
                required(args, "approval", "reason")
                require(events and not any(e.get("approval") == args["approval"] for e in ticket_events),
                        "Missing scope or reused decision")
                previous = next(e for e in reversed(events) if e["action"] in ("start", "amend"))
                if state.piece:
                    require(set(args) <= {"piece", "approval", "reason", "risk", "checks", "base"},
                            "Cannot redefine a PR or change its budget")
                    base = state.pieces[state.piece]["base"]
                    require(args.get("base", base) == base, "Keep the approved PR base")
                    previous = dict(previous, base=base)
                require(RISKS.index(args.get("risk", previous["risk"])) >= RISKS.index(previous["risk"]),
                        "Risk cannot be downgraded")
                require(not any(e["action"] == "reserve" and not any(
                    r["action"] in ("report", "recover") and r["token"] == e["token"] for r in events) for e in events),
                    "Finish reserved reviews first")
                args = {**previous, **args, "scope": previous["scope"]}
            required(args, "scope", "base", "risk")
            risk = args["risk"]
            require(risk in RISKS, "Unknown risk")
            settings = config(config_path(root))
            roles = routes(risk, settings)
            checks = args.get("checks", [])
            for check in checks:
                required(check, "name", "kind", "environment")
                for field in ("inputs", "extra", "env_keys"):
                    items = check.get(field, [])
                    require(isinstance(items, list) and all(isinstance(i, str) and i.strip() for i in items),
                            "Invalid " + field)
                require(check["kind"] in ("suite", "build", "lint", "focused", "e2e"), "Unknown check")
                require(isinstance(check.get("argv"), list) and check["argv"] and
                        all(isinstance(v, str) for v in check["argv"]), "Need literal command arguments")
                require(not filtered_suite(check), "Register filtered tests as focused, not suite")
            require(len({c["name"] for c in checks}) == len(checks), "Duplicate check")
            require(risk == "trivial" or any(c["kind"] == "suite" for c in checks), "Full suite required")
            if action == "amend":
                require({c["name"] for c in previous["checks"]} <= {c["name"] for c in checks},
                        "Cannot silently drop registered checks")
                return append({**previous, "action": "amend", "risk": risk, "base": args["base"],
                               "roles": roles, "checks": checks, "approval": args["approval"],
                               "reason": args["reason"]})
            legacy = bool(LEGACY.search(text))
            if legacy:
                required(args, "reconciled")
                require(set(args.get("covered", [])) <= {"code", "plan"} and "spent" in args,
                        "Reconcile previous stages and batch counts")
                require(isinstance(args["spent"], int) and args["spent"] >= 0, "Invalid historical count")
                legacy_coverage(text, args.get("covered", []))
            limit = int(settings.get("REVIEW_ROUNDS_MAX", 1))
            require(limit >= 1, "Invalid review budget")
            return append(dict(action="start", ticket=digest(text.splitlines()[0]), scope=args["scope"], base=args["base"], risk=risk,
                               roles=roles, checks=checks, limit=limit,
                               prior=args.get("reconciled") if legacy else None,
                               covered=args.get("covered", []) if legacy else [],
                               spent=args.get("spent", 0) if legacy else 0,
                               snapshot=snapshot(root, args)))
        require(events and events[0]["action"] == "start", "Initialize or reconcile the ticket first")
        start = next(e for e in reversed(events) if e["action"] in ("start", "amend"))
        if state.piece:
            start = dict(start, base=state.pieces[state.piece]["base"])
            if state.piece != state.order[0]:
                start.update(spent=0, covered=[s for s in start["covered"] if s == "plan"])
        snap = None if action in ("merged", "activate", "resolve-external") else snapshot(root, start)
        cutoff = state.cutoff.get(state.piece, 0)
        recent = [e for e in ticket_events[cutoff:] if state.local(e)] if cutoff else events
        needs_read = cutoff and start["roles"]["code"] and not any(
            e["action"] == "report" and e["stage"] == "code" and e["role"] in ("gap", "blind", "contract", "execution")
            for e in recent)
        origins, advisory = findings(text)
        for key in state.owners.keys() - state.modified:
            origins.pop(key, None)
        origins.update(dict.fromkeys(state.corrections(), "code"))
        active = set(origins)

        def approved():
            required(args, "approval")
            require(args["approval"] not in scopes.decisions(ticket_events), "Decision already used")

        def history(action_name, **filters):
            source = recent if action_name in ("run", "scan") else events
            return [e for e in source if e["action"] == action_name and all(e.get(k) == v for k, v in filters.items())]

        def latest(action_name, **filters):
            return next(reversed(history(action_name, **filters)), {})

        def pending():
            return [e for e in history("reserve") if not latest("report", token=e["token"])
                    and not latest("recover", token=e["token"])]

        def missing_roles(stage):
            roles = set(start["roles"][stage])
            if stage in start["covered"]:
                roles.difference_update(events[0]["roles"][stage])
            for report in history("report", stage=stage):
                roles.discard(report["role"])
                if report["role"] == "blind":
                    roles.discard(report.get("covers", "contract"))
            return roles

        def complete(stage):
            return not missing_roles(stage)

        def fresh(check, inputs=None):
            if filtered_suite(check):
                return False
            last = latest("run", name=check["name"])
            if last.get("exit") != 0:
                return False
            if hook:
                return last.get("content") == snapshot(root, start, check, snap, env=False)
            return last["inputs"] == (inputs or snapshot(root, start, check, snap))

        def validate():
            stale = [c["name"] for c in start["checks"] if not fresh(c)]
            require(not stale, "Missing or stale validation: " + ", ".join(stale))
            require(latest("scan").get("snapshot") == snap, "Missing current diff checks")

        stage = args.get("stage", "code")
        require(stage in ("plan", "code"), "Invalid stage")
        actionable = {key for key in active if origins[key] == stage}
        batch = latest("batch", stage=stage)
        result = latest("report", stage=stage, role="verify")
        recovery = latest("recover", batch=batch["batch"]) if batch else {}
        abandoned = recovery and not recovery.get("lost") and batch["batch"] != result.get("batch")
        unfinished = batch and batch["batch"] != result.get("batch") and not abandoned

        def count(target):
            batches = ticket_events if target == "plan" else events
            prior = start["spent"] if target == "code" else 0
            return prior + sum(e["stage"] == target or target in e.get("origins", {}).values()
                               for e in batches if e["action"] == "batch")

        spent = count(stage)
        control = next((e for e in reversed(events) if e["action"] in ("stop", "resume")), {})
        if action == "status":
            details = {}
            if state.piece:
                details = dict(piece=state.piece, definition=state.pieces[state.piece], sealed=list(state.sealed),
                               merged=list(state.merged), paused=list(state.paused), external=state.external,
                               activated=state.active, needs_read=bool(needs_read),
                               remaining={p: state.pending(p, snap if p == state.piece else None) for p in state.order})
            return dict(scope=start["scope"], risk=start["risk"], roles=start["roles"], pending=pending(), **details,
                        snapshot=snap, active=sorted(active), origins=origins, spent=spent, limit=start["limit"],
                        stale=[c["name"] for c in start["checks"] if not fresh(c)],
                        stopped=control if control.get("action") == "stop" else {}, batch=batch, result=result)

        def checkpoint():
            require(not pending() and control.get("action") != "stop" and complete("plan")
                    and all(latest("report", batch=b["batch"]) for b in history("batch"))
                    and all(latest("run", name=c["name"])["exit"] is not None
                            for c in start["checks"] if latest("run", name=c["name"])),
                    "Resolve pending reviews, batches, checks or stops first")
            require(not any(latest("recover", token=e["token"]).get("lost")
                            and not history("reserve", replaces=e["token"]) for e in history("recover")),
                    "Recover missing reviews first")

        if action == "pause":
            required(args, "reason")
            require(state.piece and not active and (complete("code") or not history("reserve", stage="code")),
                    "Finish outstanding findings and partial reviews first")
            checkpoint()
            error = GATE["check_findings"](path, preview=True)
            require(not error, error)
            return append(dict(action=action, snapshot=snap, fork=fork_point(root, start["base"]), reason=args["reason"]))
        if action in changes:
            spec = {k: v for k, v in args.items() if k not in ("dry_run", "approval", "digest", "reason")}
            for event in ticket_events:
                if event["action"] == action and args == dict(event["spec"], digest=event["digest"],
                                                             approval=event["approval"], reason=event["reason"]):
                    return event
            if action in ("credit-report", "supplement"):
                require(not pending() and not unfinished, "Complete outstanding reviews before reconciliation")
            if action in ("revise-scopes", "declare-deadlines"):
                checkpoint()
                require(not active, "Resolve current blockers first")
                error = GATE["check_findings"](path, preview=True)
                require(not error, error)
            data = state.change(action, spec, lines, lambda name: GATE["report_file"](path, name),
                                GATE["report_rows"], snap)
            if args.get("dry_run") is True:
                return data
            approved()
            required(args, "reason", "digest")
            require("dry_run" not in args and args["digest"] == data["digest"], "Review the exact preview")
            event = dict(action=action, version=2, approval=args["approval"], reason=args["reason"], **data)
            GATE["scope_state"](path, lines + [PREFIX + json.dumps(event)])
            append(event)
            failed = [key for key, verdict in event.get("outcomes", {}).items() if verdict != "resolved"]
            if failed:
                append(dict(action="stop", reason="Incomplete recovered review", ids=sorted(failed), snapshot=snap))
            return event
        if action == "scopes":
            spec = {k: v for k, v in args.items() if k not in ("dry_run", "approval", "digest", "reason")}
            if state.mapping:
                event = state.mapping
                require(args == dict(event["spec"], approval=event["approval"], reason=event["reason"],
                                     digest=event["digest"]), "Scope registration already exists")
                return event
            checkpoint()
            require(spec.get("pieces") and spec["pieces"][0]["base"] == start["base"], "Keep the original base")
            prior = latest("report", stage="code")
            require(not prior or prior["snapshot"] == snap, "Reconcile code drift before migration")
            mapping = scopes.preview(lines, spec, lambda name: GATE["report_file"](path, name),
                                     GATE["report_rows"], snap)
            dry = args.get("dry_run") is True
            if not dry:
                approved()
                required(args, "reason")
                require("dry_run" not in args and args.get("digest") == mapping["digest"], "Review the exact preview")
            event = dict(action="scopes", version=scopes.registration_version(spec),
                         approval="preview" if dry else args["approval"],
                         reason="preview" if dry else args["reason"], **mapping)
            error = GATE["check_findings"](path, lines=lines + [PREFIX + json.dumps(event)], preview=True)
            require(not error, error)
            if dry:
                return dict(mapping, spent={s: count(s) for s in ("plan", "code")})
            return append(event)
        if action in ("activate", "merged"):
            required(args, "piece")
            if action == "activate":
                approved()
                event = dict(action=action, piece=args["piece"], approval=args["approval"])
                if args["piece"] in state.paused:
                    definition = state.pieces[args["piece"]]
                    event.update(snapshot=snapshot(root, definition), fork=fork_point(root, definition["base"]),
                                 reconciled=args.get("reconciled"))
            else:
                required(args, "head", "target", "evidence")
                points = [args["target"], args["target"].split("/", 1)[-1], *args.get("due", [])]
                error = GATE["check_ledgers"](path, due=points, focus=args["piece"])
                require(not error, error)
                event = dict(action=action, version=2, due=args.get("due", []),
                             **{k: args[k] for k in ("piece", "head", "target", "evidence")})
            GATE["scope_state"](path, lines + [PREFIX + json.dumps(event)])
            return append(event)
        if action == "run":
            check = next((c for c in start["checks"] if c["name"] == args.get("name")), None)
            require(check, "Unknown command")
            require(not filtered_suite(check), "Amend the filtered suite before running")
            before = snapshot(root, start, check, snap)
            if fresh(check, before) and not args.get("force"):
                return dict(reused=True, name=check["name"], inputs=before)
            # An interrupted attempt must supersede any older success.
            content = snapshot(root, start, check, snap, env=False)
            append(dict(action="run", name=check["name"], inputs=before, content=content, exit=None))
            cwd = (root / check.get("cwd", ".")).resolve()
            require(cwd.is_relative_to(root.resolve()), "Check directory outside repo")
            fcntl.flock(ledger, fcntl.LOCK_UN)
            code = execute(check, cwd)
            fcntl.flock(ledger, fcntl.LOCK_EX)
            ledger.seek(0)
            text = ledger.read()
            require(GATE["scope_state"](path, text.splitlines()).piece == state.piece,
                    "PR changed during validation")
            require(snapshot(root, start, check) == before, "Validation changed its inputs")
            record = append(dict(action="run", name=check["name"], inputs=before, content=content, exit=code))
            require(code == 0, "Validation failed")
            return record
        if action == "scan":
            required(args, "evidence")
            skip = not start["roles"]["code"] and not history("scan")
            return append(dict(action=action, snapshot=snap, evidence=args["evidence"]),
                          ["Review IDs | none"] if skip else [])
        if action == "reconcile":
            require(not pending(), "Finish pending reports first")
            preview, additions = GATE["reconciliation"](path, text.splitlines(), args.get("sources"))
            if args.get("dry_run") is True:
                return preview
            required(args, "approval", "reason", "digest")
            require("dry_run" not in args and args["digest"] == preview["digest"], "Review the exact dry run again")
            require(not any(e.get("approval") == args["approval"] for e in ticket_events), "Decision already used")
            return append(dict(action=action, approval=args["approval"], reason=args["reason"], **preview), additions)
        if action == "recover":
            required(args, "approval", "reason", "token")
            slot = latest("reserve", token=args["token"])
            require(slot, "No pending reservation")
            lost = slot["snapshot"] == snap
            # Retire an unused replacement grant if its frozen candidate no longer exists.
            prior = latest("recover", token=slot["token"])
            retire = not lost and prior.get("lost") and not history("reserve", replaces=slot["token"])
            require(slot in pending() or retire, "No pending reservation")
            if lost:
                require(args.get("lost") is True and control.get("action") == "stop"
                        and history("use", token=slot["token"]), "Recover the pending report instead")
            require(not any(e.get("approval") == args["approval"] for e in ticket_events), "Decision already used")
            return append(dict(action="recover", token=slot["token"], stage=slot["stage"],
                               batch=slot["batch"], lost=lost, approval=args["approval"], reason=args["reason"]))
        if action == "stop":
            required(args, "reason")
            return append(dict(action=action, reason=args["reason"], ids=sorted(active), snapshot=snap))

        def policy():
            return digest([GATE["standing_checks"](), GATE["checklist_headings"](root)])

        def decision_ids(kind, target):
            ids = active
            if kind == "gap" and target == "code" and state.piece:
                ids = set(state.pending(state.piece, snap))
                prior = latest("report", stage="code")
                require(not active and (not prior or prior["snapshot"] == snap or needs_read
                                        or (not ids and start["action"] == "amend")),
                        "Freeze corrections before editing. A gap cannot verify a fix")
                require(not any((key, state.piece, snap) in state.gaps for key in ids),
                        "Recover the original gap report")
            return sorted(ids)

        if action == "extend":
            required(args, "approval", "reason")
            require(not any(e.get("approval") == args["approval"] for e in ticket_events), "Decision already used")
            requested = decision_ids(args.get("kind"), stage)
            require(args.get("ids") == requested, "Approval must name exact outstanding IDs")
            require(not pending(), "Recover the pending report first")
            require(args.get("kind") in ("batch", "blind", "gap", "resume"), "Invalid extension")
            return append(dict(action=action, stage=stage, kind=args["kind"], approval=args["approval"],
                               reason=args["reason"], ids=requested, snapshot=snap))

        def permit(kind, target=stage):
            item = latest("extend", kind=kind, stage=target)
            require(item in ticket_events[state.since:], "Need fresh approval")
            require(item and item["snapshot"] == snap and item["ids"] == decision_ids(kind, target)
                    and not any(item["approval"] in (e.get("permit"), e.get("plan_permit")) for e in ticket_events),
                    "Need fresh approval")
            return item["approval"]

        if action == "resume":
            require(control.get("action") == "stop", "No stop to resume")
            return append(dict(action=action, permit=permit("resume")))
        if control.get("action") == "stop" and action != "report":
            raise ValueError("Stopped: " + control["reason"])
        code_started = any(e["role"] != "verify" for e in history("reserve", stage="code"))
        if stage == "plan" and action in ("batch", "reserve"):
            implementation = latest("batch", stage="code")
            if "origins" in implementation:
                require(latest("report", batch=implementation["batch"]), "Finish implementation verification first")
        if action == "batch":
            prior = latest("report", stage=stage)
            if stage == "code" and (prior or stage in start["covered"]) and not abandoned:
                require((prior or start)["snapshot"] == snap, "Reconcile uncovered changes before fixes")
            mixed = args.get("implementation") is True
            extra = {}
            if mixed:
                require(stage == "code" and set(origins.values()) == {"plan", "code"} and complete("plan"),
                        "Implementation needs both origins and completed plan reviews")
                plan = latest("batch", stage="plan")
                require(not plan or latest("report", stage="plan", role="verify").get("batch") == plan["batch"],
                        "Plan verification incomplete")
                actionable = active
                extra["origins"] = origins
                if count("plan"):
                    extra["plan_permit"] = permit("batch", "plan")
            before_code = mixed and not code_started
            require(not pending() and (complete(stage) or before_code) and not unfinished,
                    "Complete existing reviews first")
            if stage == "plan":
                require(start["roles"]["plan"], "No routed plan review")
            cases = args.get("cases")
            require(isinstance(cases, dict), "Supply frozen cases")
            check_ids("cases", actionable, cases)
            require(cases, "No actionable cases")
            required(cases, *cases)
            if spent >= start["limit"]:
                approval = permit("batch")
            elif spent:
                required(args, "approval")
                require(not any(e.get("approval") == args["approval"] for e in ticket_events), "Fresh ID decision required")
                approval = args["approval"]
            else:
                approval = None
            return append(dict(action=action, stage=stage, batch=secrets.token_hex(8), cases=cases,
                               snapshot=snap, permit=approval, approval=approval, **extra))
        if action == "reserve":
            role = args.get("role")
            approval = covers = None
            replaces = args.get("replaces")
            if replaces:
                original = latest("reserve", token=replaces)
                grant = latest("recover", token=replaces)
                require(grant.get("lost") and not history("reserve", replaces=replaces)
                        and original["stage"] == stage and original["role"] == role
                        and original["snapshot"] == snap and original["plan_digest"] == args.get("plan_digest"),
                        "Replacement must match a lost reservation exactly once")
                approval = grant["approval"]
                covers = original.get("covers")
            if stage == "code":
                if state.piece and not code_started:
                    require(not any(e.get("stage") == "code" and e["action"] == "reserve"
                                    and not state.local(e) and e["snapshot"] == snap for e in ticket_events),
                            "Candidate already reviewed in another PR")
                if role in start["roles"]["code"] and not code_started:
                    require("plan" not in origins.values(), "Resolve outstanding plan findings first")
                require(complete("plan") and not any(p["stage"] == "plan" for p in pending()), "Plan review incomplete")
                plan = latest("batch", stage="plan")
                if plan:
                    require(latest("report", stage="plan", role="verify").get("batch") == plan["batch"],
                            "Plan verification incomplete")
                validate()
            if role == "verify":
                require(unfinished and latest("reserve", batch=batch["batch"]).get("token") == replaces,
                        "Batch already dispatched or absent")
                if "origins" in batch:
                    require(origins == batch["origins"], "Implementation membership or origin changed")
                else:
                    check_ids("batch membership", set(batch["cases"]), actionable)
                require(stage == "plan" or snap != batch["snapshot"], "No fix delta")
            elif not replaces and role in ("blind", "gap"):
                if role == "blind":
                    missing = missing_roles(stage)
                    for stale in reversed(history("recover", stage=stage)):
                        if stale.get("lost"):
                            continue
                        slot = latest("reserve", token=stale["token"])
                        target = slot.get("covers") or slot["role"]
                        if target in missing:
                            covers = target
                            break
                gap = role == "gap" and start["action"] == "amend" and (
                    stage in start["covered"] or latest("report", stage=stage))
                require(not pending() and not unfinished and (complete(stage) or covers or gap),
                        "Finish existing review first")
                if state.piece and role == "gap" and stage == "code" and not gap:
                    require(needs_read or state.pending(state.piece, snap), "No uncovered obligation")
                approval = permit(role)
            elif not replaces:
                require(role in missing_roles(stage), "Outside approved route")
                require(not latest("reserve", stage=stage, role=role), "Already reserved")
                prior = latest("reserve", stage=stage)
                if not prior and stage in start["covered"]:
                    prior = start
                require(not prior or prior["snapshot"] == snap, "Review inputs changed")
                # Pre-discovery implementation checks never fill a routed discovery role.
                ordinary = any("origins" not in b for b in history("batch", stage=stage))
                require(not unfinished and (not ordinary or (start["action"] == "amend"
                        and role not in events[0]["roles"][stage])), "Discovery closed")
            plan_digest = None
            if stage == "plan":
                plan_digest = args.get("plan_digest", "")
                require(re.fullmatch(r"[a-f0-9]{64}", plan_digest), "Supply the plan and contract digest")
                prior = latest("reserve", stage="plan")
                if prior and role in start["roles"]["plan"]:
                    require(prior["plan_digest"] == plan_digest, "Plan changed during review")
                if prior and role == "verify" and not replaces:
                    require(prior["plan_digest"] != plan_digest, "No plan delta")
            extra = {}
            if state.piece and stage == "code":
                extra["version"] = 3
                if replaces:
                    if "brief" in original:
                        extra["brief"] = original["brief"]
                elif role in ("gap", "verify") or args.get("assign") or args.get("unchanged"):
                    brief = state.brief(role, snap, args.get("assign", []), args.get("unchanged", {}),
                                        args.get("changes"), policy())
                    require(not any(set(brief["criteria"]) & set(slot.get("brief", {}).get("criteria", {}))
                                    for slot in pending()), "Assignment already reserved")
                    if brief["criteria"] or brief["cases"] or brief["unchanged"]:
                        extra["brief"] = brief
            else:
                require(not args.get("assign") and not args.get("unchanged"), "No scoped code assignment")
            return append(dict(action=action, stage=stage, role=role, token=secrets.token_hex(16), **extra,
                               plan_digest=plan_digest, replaces=replaces, covers=covers,
                               snapshot=snap, batch=batch["batch"] if role == "verify" else None, permit=approval))
        if action in ("use", "report", "retry"):
            required(args, "token")
            token = args["token"]
            slot = latest("reserve", token=token)
            require(slot in pending(), "Missing or completed reservation")
            require(slot["snapshot"] == snap, "Candidate changed during review")
            used = history("use", token=token)
            retries = history("retry", token=token)
            if action == "retry":
                required(args, "failure")
                require(used and not retries and args.get("no_report") is True, "Recover the original report")
                return append(dict(action=action, token=token, failure=args["failure"]))
            if action == "use":
                require(len(used) == len(retries), "Dispatch already consumed")
                if "brief" in slot:
                    require(args.get("brief") == slot["brief"] and policy() == slot["brief"]["policy"],
                            "Use the exact reserved review criteria")
                    return append(dict(action=action, token=token, brief=slot["brief"]))
                return append(dict(action=action, token=token))
            required(args, "evidence")
            require(len(used) > len(retries), "Dispatch missing")
            ids = args.get("ids")
            require(isinstance(ids, list) and all(re.fullmatch(r"F\d+", k) for k in ids), "Supply report inventory")
            require(len(ids) == len(set(ids)), "Duplicate report IDs")
            lines = ["Review IDs | " + (" ".join(ids) or "none")]
            report = dict(slot, action="report", ids=ids, evidence=args["evidence"])
            failed = set()
            if state.piece:
                require(not set(ids).intersection(state.owners), "Use distinct IDs for code defects")
            if "brief" in slot:
                require(policy() == slot["brief"]["policy"], "Review policy changed")
            elif "fulfills" in args:
                require(slot.get("version") != 3, "Assign obligations before dispatch")
                require(state.piece and isinstance(args["fulfills"], list)
                        and set(args["fulfills"]) <= state.pending(state.piece, snap).keys(),
                        "Only pending obligations of this PR can be satisfied")
                report["fulfills"] = args["fulfills"]
                report["sha256"] = scopes.proof(report, args["fulfills"],
                                                lambda name: GATE["report_file"](path, name),
                                                GATE["report_rows"], state.owners, ticket_events)
            if slot.get("version") == 3 and "brief" not in slot and state.owners:
                body = args["evidence"]
                if "\n" not in body and (body.endswith((".txt", ".md"))
                                         or (not re.search(r"\s", body) and (path.parent / body).is_file())):
                    body, report["sha256"] = GATE["report_file"](path, body)
                require(not state.owners.keys() & GATE["report_rows"](body).keys(),
                        "Do not omit an obligation verdict. Reconcile the independent report")
            if slot["role"] == "verify":
                frozen = latest("batch", batch=slot["batch"])["cases"]
                verdicts, proof = args.get("verdicts", {}), args.get("proof", {})
                require(isinstance(verdicts, dict) and isinstance(proof, dict), "Supply verdict and proof maps")
                require(not set(ids).intersection(frozen), "Use ids only for new findings")
                check_ids("verdicts", frozen, verdicts)
                check_ids("proof", frozen, proof)
                observations = args.get("observations", {})
                require(isinstance(observations, dict) and set(observations) <= advisory - set(frozen),
                        "Only unselected or deferred advisories can be observations")
                require(all(v in GATE["VERDICTS"] for v in observations.values()), "Unknown observation")
                report.update(inventory_checked=True, observations=observations)
                failed.update(k for k, v in observations.items() if v == "regressed")
                name = args["evidence"]
                inline = "\n" in name or re.match(r"\s*\|?\s*F\d+\s*[:|]", name)
                file_reference = not inline and (re.search(r"\.(?:md|txt)\b", name, re.I)
                                                  or (not re.search(r"\s", name) and (path.parent / name).is_file()))
                if "brief" not in slot and (inline or observations or file_reference):
                    if inline:
                        body = name
                    else:
                        body, report["sha256"] = GATE["report_file"](path, name)
                    scopes.reviewed_rows(body, GATE["report_rows"], {**verdicts, **observations}, [])
                required(proof, *frozen)
                for key, verdict in verdicts.items():
                    require(verdict in GATE["VERDICTS"], "Unknown verdict")
                    require(not re.search(r"[|\r\n]", proof[key]), "Use single-line evidence")
                    if verdict == "resolved":
                        if key in state.owners:
                            continue
                        lines.append(f"Finding {key} | fixed | {proof[key]} | verified by {token} @ {snap}")
                    else:
                        failed.add(key)
                report.update(verdicts=verdicts, proof=proof)
            if "brief" in slot:
                parsed = scopes.assessment(report, lambda name: GATE["report_file"](path, name),
                                           GATE["report_rows"], ticket_events)
                require("fulfills" not in args or args["fulfills"] == parsed["fulfills"],
                        "Use the complete independent verdict inventory")
                report.update(parsed)
                failed.update(key for key, verdict in parsed["outcomes"].items() if verdict != "resolved")
            if state.piece:
                if "local" in args:
                    require(not args.get("blocker") and not failed, "Keep unresolved regressions ticket-wide")
                    report["local"] = args["local"]
                GATE["scope_state"](path, text.splitlines() + [PREFIX + json.dumps(dict(report, piece=state.piece))])
            append(report, lines)
            if failed or args.get("blocker"):
                append(dict(action="stop", reason="Incomplete verification or regression",
                            ids=sorted(failed.union(ids)), snapshot=snap))
            return report
        if action == "evidence":
            kinds = args.get("kinds", ["suite"])
            for kind in kinds:
                checks = [c for c in start["checks"] if c["kind"] == kind]
                require(checks and all(fresh(c) for c in checks), "Missing proof: " + kind)
            return dict(verified=kinds)
        require(action in ("ready", "publish", "ship") or (action == "seal" and state.piece), "Unknown action")
        require(not pending() and all(complete(s) for s in ("code", "plan")), "Missing reviews")
        for lost in history("recover", lost=True):
            if latest("recover", token=lost["token"]).get("lost"):
                require(latest("reserve", replaces=lost["token"]), "Lost report still unverified")
        for item in history("batch"):
            if latest("report", batch=item["batch"]):
                continue
            require(latest("recover", batch=item["batch"]), "Unverified batch")
            require(any(e.get("role") == "verify" and e["stage"] == item["stage"]
                        and e["action"] == "report" and set(item["cases"]) <= set(e["verdicts"])
                        for e in events[events.index(item) + 1:]), "Recovered batch still unverified")
        require(not needs_read, "Changed dependency needs current independent review")
        points = set(args.get("due", []))
        if action in ("publish", "ship"):
            points.update([start["base"], start["base"].split("/", 1)[-1]])
            if action == "ship":
                points.update(latest("publish", token=args.get("token")).get("due", []))
        if state.piece:
            target = state.pieces[state.piece]["target"]
            if action in ("publish", "ship"):
                points.update([target, target.split("/", 1)[-1]])
                if action == "publish":
                    require(args.get("target") == target and scopes.target_matches(args.get("command", ""), target),
                            "Confirm the approved PR target")
        error = GATE["check_ledgers"](path, due=points)
        require(not error, error)
        validate()
        candidate = latest("report", stage="code")
        if candidate or "code" in start["covered"]:
            require((candidate or start)["snapshot"] == snap, "Unreviewed changes")
        if action == "ready":
            return dict(ready=True, snapshot=snap)
        if action == "seal":
            clean = not git(root, "status", "--porcelain", "--untracked-files=all")
            return append(dict(action="seal", version=2, snapshot=snap, head=revision(root, "HEAD"), clean=clean))
        require(not scan_secrets(root, start["base"]), "Possible secret in outgoing changes or local state")
        require(not git(root, "status", "--porcelain", "--untracked-files=all"), "Unpublished local changes")
        head = revision(root, "HEAD")
        if action == "publish":
            required(args, "approval", "command")
            require(not any(e.get("approval") == args["approval"] for e in ticket_events), "Publication approval already used")
            return append(dict(action=action, token=secrets.token_hex(16), head=head, snapshot=snap,
                               approval=args["approval"], command=args["command"],
                               due=args.get("due", []), **(dict(target=target) if state.piece else {})))
        required(args, "token", "command")
        grant = latest("publish", token=args["token"])
        require(grant and grant in ticket_events[state.since:] and not latest("ship", token=grant["token"])
                and grant["snapshot"] == snap
                and grant["head"] == head and grant["command"] == args["command"], "Missing publish permission")
        return append(dict(action=action, token=grant["token"]))


if __name__ == "__main__":
    try:
        action = sys.argv[1]
        if action == "config":
            output = config(config_path(project_root()))
        else:
            payload = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
            output = transition(Path.cwd() / ".n2i-dev-cycle/progress.md", action, payload)
        print(json.dumps(output, sort_keys=True))
    except (OSError, ValueError, TypeError, KeyError, IndexError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc) or "Invalid cycle request")
