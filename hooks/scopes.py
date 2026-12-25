"""Replay an opt-in PR breakdown inside a single ticket ledger."""
import copy
import hashlib
import json
import re
import shlex


def require(ok, message):
    if not ok:
        raise ValueError(message)


WAITS = re.compile(r"ticket (\S+), due ([^:]*[^:\s])\s*: (\S.*)")


def required_waits(lines):
    blockers, waits = set(), {}
    for line in lines:
        fields = [part.strip() for part in line.split("|")]
        match = re.fullmatch(r"Finding (F[0-9]+)", fields[0])
        if not match or len(fields) != 4:
            continue
        key = match.group(1)
        waits.pop(key, None)
        if fields[1] == "open" and fields[2] in ("Critical", "Required"):
            blockers.add(key)
        wait = WAITS.fullmatch(fields[2])
        if fields[1] == "deferred" and key in blockers and wait:
            waits[key] = (key, *wait.groups())
    return waits


def point(value):
    return re.sub(r"[^a-z0-9]", "", re.sub(r"^\s*due\s+", "", value.casefold()))


def identifier(value):
    return isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]*", value)


def present(value):
    return isinstance(value, str) and value.strip()


def decisions(events):
    return {e["approval"] for e in events if e.get("approval")}


def entries(lines):
    return [(n, json.loads(line[8:])) for n, line in enumerate(lines, 1) if line.startswith("Cycle | ")]


def registration_version(spec):
    return 3 if "deadlines" in spec else 2 if "external" in spec else 1


def target_matches(command, target):
    words = shlex.split(command)
    # The gate already decided this publishes. Any forge CLI call must name its target.
    create = re.search(r"""(?:^|[\s;&|("'`/])(?:gh|glab)\s""", command)
    flags = ("--target-branch", "-b") if "glab" in words else ("--base", "-B")
    found = False
    for i, word in enumerate(words):
        flag, sep, value = word.partition("=")
        if flag in flags:
            found = True
            if not sep:
                value = words[i + 1] if i + 1 < len(words) else ""
            if value != target:
                return False
    return found or not create


def consumed(events, report):
    trail = [x for x in events if x.get("token") == report["token"]]
    return ([x["action"] for x in trail] in (["reserve", "use"], ["reserve", "use", "retry", "use"])
            and all(report[k] == v for k, v in trail[0].items() if k != "action"))


def known_points(pieces, names):
    return {point(v) for item in pieces for value in (item["id"], item["base"], item["target"])
            for v in (value, value.split("/", 1)[-1])} | set(map(point, names))


def validate_deadlines(spec, pieces, waits, external, previous):
    require(isinstance(spec, dict) and set(spec) == {"points", "triggers"}, "Declare points and triggers")
    names, triggers = spec["points"], spec["triggers"]
    require(isinstance(names, list) and all(identifier(p) for p in names)
            and len(names) == len(set(map(point, names))) and isinstance(triggers, dict)
            and triggers.keys() == waits.keys(), "Declare individual triggers for every Required deferral")
    require(not set(map(point, names)) & known_points(pieces, []), "Milestone duplicates an existing PR or branch")
    known = known_points(pieces, names)
    for key, aliases in triggers.items():
        require(isinstance(aliases, list) and aliases and all(present(p) and point(p) in known for p in aliases)
                and len(aliases) == len(set(map(point, aliases)))
                and set(map(point, previous.get(key, []))) <= set(map(point, aliases)),
                "Unknown, duplicate or removed trigger for " + key)
    require(all(point(item["due"]) in known for item in external.values()), "Unknown external milestone")


def preview(lines, spec, file, rows, snapshot, replay=False):
    """Bind the approved breakdown to the entire prefix and retained evidence."""
    require(set(spec) <= {"pieces", "owners", "plan", "inventory", "milestones", "proofs", "external", "deadlines"},
            "Unknown scope fields")
    pieces, owners = spec["pieces"], spec["owners"]
    require(isinstance(pieces, list) and len(pieces) >= 2 and isinstance(owners, dict),
            "Supply the ordered PRs and their obligations")
    for item in pieces:
        require(isinstance(item, dict) and set(item) == {"id", "work", "base", "target"}
                and identifier(item["id"]) and all(present(v) for v in item.values()), "Invalid PR definition")
    order = [item["id"] for item in pieces]
    require(len(set(map(point, order))) == len(order), "Duplicate PR")
    plan, sha = file(spec["plan"])
    history = entries(lines)
    current, critical, code, inventory = set(), set(), set(), set()
    states, openings, deferred, invalid, reports, files = {}, {}, {}, {}, {}, {}
    boundary = len(lines) + 1
    for n, event in history:
        action = event["action"]
        if action in ("run", "scan", "publish"):
            boundary = min(boundary, n)
        if event.get("stage") == "code" and action in ("reserve", "batch", "report"):
            boundary = min(boundary, n)
            code.update(event.get("ids", []))
            code.update(event.get("cases", {}))
            code.update(event.get("verdicts", {}))
        if action == "report":
            name = event["evidence"]
            if name.endswith((".md", ".txt")) or "sha256" in event:
                body, digest = file(name)
                require(event.get("sha256", digest) == digest, "Changed review evidence")
                files[name] = digest
                reports[event["token"]] = (n, event, body)
    for n, line in enumerate(lines, 1):
        if re.match(r"^Phase [4578]:", line):
            boundary = min(boundary, n)
        if line.startswith("Review IDs | "):
            inventory.update(line.split()[3:])
        if not line.startswith("Finding F"):
            continue
        fields = [x.strip() for x in line.split("|")]
        require(len(fields) == 4, "Malformed finding")
        label, state, basis, evidence = fields
        key = label.split()[-1]
        require(key not in invalid, "Reopening cannot repair a historical deferral")
        states[key] = state
        if state == "open":
            openings[key] = n
            if basis == "Critical":
                critical.add(key)
            if basis == "Required" and evidence.startswith("current:"):
                current.add(key)
        if state == "deferred":
            deferred[key] = n
            if key in current:
                invalid[key] = n
    inventory.discard("none")
    extra = spec.get("inventory", [])
    require(isinstance(extra, list) and sorted(extra) == sorted(states.keys() - inventory)
            and all(states[k] == "noted" for k in extra) and inventory <= states.keys(),
            "Reconcile inventory first. Only missing noted advisories may be added")
    eligible = {k for k in current if states[k] in ("open", "deferred")}
    require(set(owners) == eligible and not eligible.intersection(critical | code),
            "Map every planned obligation. Current code defects and Critical findings cannot move")
    for key, parts in owners.items():
        require(history[0][0] < openings[key] < boundary and re.search(rf"\b{key}\b", plan)
                and isinstance(parts, dict) and parts and set(parts) <= set(order)
                and all(present(v) for v in parts.values()), "Missing approved work or owner for " + key)
        if key in invalid:
            due = re.search(r", due ([^:]+):", lines[invalid[key] - 1])
            later = [p for p in order[1:] if p in parts]
            require(due and later and point(due[1]) == point(later[0]), "Changed due point for " + key)
    for key, points in spec.get("milestones", {}).items():
        require(key in deferred and key not in owners and states[key] == "deferred"
                and isinstance(points, list) and points and all(present(p) for p in points),
                "Invalid extra due points")
    external = spec.get("external", {})
    require(isinstance(external, dict), "Expected external obligations by ID")
    for key, share in external.items():
        require(key in owners and isinstance(share, dict) and set(share) == {"ticket", "due", "criterion"}
                and all(present(v) and not re.search(r"[|\r\n]", v) for v in share.values())
                and all(v == v.strip() for v in share.values()) and point(share["due"]), "Invalid external obligation for " + key)
    waits = {k: v for k, v in required_waits(lines).items() if k not in owners}
    if not replay:
        require(spec.get("milestones", {}).keys() <= waits.keys(), "Only Required deferrals have milestones")
        if "deadlines" not in spec:
            known = known_points(pieces, [])
            require(all(point(value[2]) in known or key in spec.get("milestones", {}) or identifier(value[2])
                        for key, value in waits.items()), "Declare individual deadline triggers")
    if "deadlines" in spec:
        validate_deadlines(spec["deadlines"], pieces, waits, external, spec.get("milestones", {}))
    if not replay:
        for token in set(spec.get("proofs", {}).values()):
            require(token in reports, "Missing retained report")
            mentioned = rows(reports[token][2]).keys() & owners.keys()
            require(mentioned == {k for k, t in spec["proofs"].items() if t == token},
                    "Review the complete original obligation inventory")
    for key, token in spec.get("proofs", {}).items():
        require(order[0] in owners.get(key, {}) and token in reports, "No original report for " + key)
        n, report, body = reports[token]
        require(report["stage"] == "code" and report["role"] in ("contract", "execution")
                and report["snapshot"] == snapshot and consumed([e for i, e in history if i < n], report)
                and rows(body).get(key) == "resolved", "Missing independent evidence for " + key)
        for later, other, text in reports.values():
            if later > n and other["stage"] == "code":
                require(not re.search(rf"\b{key}\b", text), "Check later evidence for " + key)
    data = dict(spec=spec, invalid=invalid, files=files, plan_hash=sha, snapshot=snapshot)
    data["digest"] = hashlib.sha256(json.dumps([lines, data], sort_keys=True).encode()).hexdigest()
    return data


def reviewed_rows(body, rows, expected, assigned):
    """Parse the whole report once. Only the independent reader supplies obligation verdicts."""
    actual = rows(body)
    required = set(expected) | set(assigned)
    require(set(actual) == required,
            f"Report rows mismatch: missing {sorted(required - actual.keys())}, extra {sorted(actual.keys() - required)}")
    conflicts = sorted(k for k in expected if actual[k] != expected[k])
    require(not conflicts, "Conflicting report verdicts: " + ", ".join(conflicts))
    return {k: actual[k] for k in assigned}


def assessment(report, file, rows, history):
    brief = report["brief"]
    name = report["evidence"]
    body, sha = file(name)
    require(not body.startswith("Independent review | ") and not any(
        e.get("evidence") == name or e.get("sha256") == sha for e in history
        if e["action"] in ("report", "resolve-external", "supplement", "credit-report")),
        "Need distinct independent PR evidence")
    expected = {**report.get("verdicts", {}), **report.get("observations", {})}
    confirmed = re.findall(r"^Unchanged (F[0-9]+): [^\s].*$", body, re.M)
    require(len(set(confirmed)) == len(confirmed) and set(confirmed) <= brief["unchanged"].keys(),
            "Confirm each unaffected obligation independently")
    challenged = brief["unchanged"].keys() - set(confirmed)
    results = reviewed_rows(body, rows, expected, brief["criteria"].keys() | challenged)
    require(all(results[k] != "resolved" for k in challenged), "Missing independent impact confirmation")
    require(not any(re.search(r"\b(?:partial|unverified|regressed|unresolved|not unchanged)\b", line, re.I)
                    for line in body.splitlines() if line.startswith("Unchanged ")), "Ambiguous impact confirmation")
    return dict(outcomes=results, fulfills=sorted(k for k, v in results.items() if v == "resolved"), sha256=sha)


def proof(slot, ids, file, rows, owners, history):
    require(not any(e.get("evidence") == slot["evidence"] for e in history
                    if e["action"] in ("report", "resolve-external")),
            "Evidence already registered")
    require(slot["stage"] == "code" and slot["role"] in ("contract", "execution", "gap")
            and isinstance(ids, list) and ids and len(ids) == len(set(ids))
            and all(slot["piece"] in owners.get(k, {}) for k in ids)
            and not set(ids).intersection(slot["ids"]), "Invalid obligation assignment")
    body, sha = file(slot["evidence"])
    require(not body.startswith("Independent review | ") and not any(
        e["action"] == "resolve-external" and e["sha256"] == sha for e in history),
        "External review cannot satisfy a PR")
    reviewed_rows(body, rows, dict.fromkeys(ids, "resolved"), [])
    return sha


class Scopes:
    def __init__(self, lines, file, rows):
        self.piece = None
        self.order = []
        self.owners = {}
        self.invalid = {}
        self.milestones = {}
        self.external = {}
        self.paused = {}
        self.previous = {}
        self.cutoff = {}
        self.sealed = {}
        self.merged = {}
        self.done = {}
        self.failed = set()
        self.gaps = set()
        self.plans = []
        self.local_findings = {}
        self.redistributed = {}
        local_at = {}
        self.deadlines = None
        self.inventory = []
        self.mapping = None
        self.number = 0
        self.events = []
        self.modified = set()
        self.pieces = {}
        self.active = True
        self.since = 0
        for n, e in entries(lines):
            require(isinstance(e, dict) and e.get("action"), "Malformed cycle event")
            action = e["action"]
            if action == "scopes":
                require(not self.piece and e["version"] == registration_version(e["spec"])
                        and self.events and self.events[0]["action"] == "start"
                        and self.events[0]["ticket"] == hashlib.sha256(json.dumps(lines[0]).encode()).hexdigest(),
                        "Invalid scope registration")
                expected = preview(lines[:n - 1], e["spec"], file, rows, e["snapshot"], replay=True)
                require(all(e[k] == v for k, v in expected.items())
                        and present(e["reason"]) and present(e["approval"])
                        and e["approval"] not in decisions(self.events), "Invalid scope approval or history")
                self.mapping = e
                self.plans.append(e["plan_hash"])
                self.number = n
                spec = copy.deepcopy(e["spec"])
                self.external = spec.get("external", {})
                self.pieces = {i["id"]: i for i in spec["pieces"]}
                self.order = list(self.pieces)
                self.piece = self.order[0]
                self.invalid = e["invalid"]
                self.inventory = spec.get("inventory", [])
                self.owners = spec["owners"]
                self.milestones = spec.get("milestones", {})
                if "deadlines" in spec:
                    self.declare(spec["deadlines"], lines[:n - 1])
                for key in spec.get("proofs", {}):
                    self.done[key, self.piece] = e["snapshot"]
            elif action in ("revise-scopes", "resolve-external", "declare-deadlines", "credit-report", "supplement"):
                expected = self.change(action, e["spec"], lines[:n - 1], file, rows, e["snapshot"])
                require(e["version"] == 2 and all(e[k] == v for k, v in expected.items())
                        and present(e["reason"]) and present(e["approval"])
                        and e["approval"] not in decisions(self.events), "Invalid scope change or history")
                spec = e["spec"]
                if action in ("credit-report", "supplement"):
                    self.credit(e)
                elif action == "resolve-external":
                    del self.external[spec["id"]]
                elif action == "declare-deadlines":
                    self.declare(spec["deadlines"], lines[:n - 1])
                    self.since = len(self.events)
                else:
                    self.plans.append(e["plan_hash"])
                    new = spec["add"]["id"]
                    self.order.insert(self.order.index(spec["after"]) + 1, new)
                    self.pieces[new] = spec["add"]
                    for key, part in spec["split"].items():
                        if "coverage" in part:
                            self.redistributed.setdefault((key, spec["after"]), set()).add(new)
                        self.owners[key][new] = part["add"]
                        self.owners[key][spec["after"]] = part["keep"]
                    self.since = len(self.events)
            elif action == "activate":
                piece = e["piece"]
                require(self.piece and not self.active and piece in self.order and piece not in self.merged
                        and present(e["approval"]) and e["approval"] not in decisions(self.events)
                        and all(p in self.sealed for p in self.order[:self.order.index(piece)]),
                        "Finish the preceding PRs and approve this PR")
                self.piece = piece
                self.since = len(self.events)
                if piece in self.paused:
                    paused = self.paused.pop(piece)
                    if e["snapshot"] != paused["snapshot"]:
                        require(present(e.get("reconciled")) and present(e["fork"])
                                and paused["fork"] != e["fork"], "Restore the paused candidate or reconcile a changed base")
                        self.invalidate(piece)
                if piece in self.sealed:
                    self.previous[piece] = self.sealed.pop(piece)
                self.active = True
            elif action == "merged":
                piece = e["piece"]
                require(piece in self.sealed and self.sealed[piece]["clean"] and piece not in self.merged
                        and (e.get("version") != 2 or all(p in self.sealed for p in self.order[:self.order.index(piece)]))
                        and e["head"] == self.sealed[piece]["head"] and present(e["evidence"])
                        and e["target"] == self.pieces[piece]["target"], "Confirm the sealed head and target")
                self.merged[piece] = e
            elif self.piece:
                require(e.get("piece") == self.piece and self.active, "Event outside active PR")
                if action == "pause":
                    require(present(e["reason"]) and present(e["snapshot"]) and present(e["fork"]), "Invalid pause")
                    self.paused[self.piece] = e
                    self.active = False
                if action == "seal":
                    previous = self.previous.pop(self.piece, None)
                    if previous and e.get("version") == 2 and previous["snapshot"] != e["snapshot"]:
                        for later in self.order[self.order.index(self.piece) + 1:]:
                            if later not in self.merged and (later in self.paused or later in self.sealed
                                                             or later in self.previous):
                                self.invalidate(later)
                    self.sealed[self.piece] = e
                    self.active = False
                if action == "reserve" and "brief" in e:
                    brief = e["brief"]
                    expected = self.brief(e["role"], e["snapshot"], list(brief["criteria"]),
                                          brief["unchanged"], brief["changes"], brief["policy"])
                    require(expected == brief and e["stage"] == "code", "Changed assignment")
                if action == "report" and "local" in e:
                    local = e["local"]
                    require(e.get("version") == 3 and e["stage"] == "code" and consumed(self.events, e)
                            and isinstance(local, dict) and local.keys() <= set(e["ids"])
                            and all(present(reason) for reason in local.values()), "Attribute only new local findings")
                    for key in local:
                        require(key not in local_at and not any(line.startswith("Finding " + key + " |")
                                for line in lines[:n - 1]), "Cannot change finding ownership")
                        local_at[key] = n
                        self.local_findings[key] = self.piece
                if action == "report" and e["stage"] == "code":
                    if e.get("role") == "gap" and "version" not in e:
                        for grant in self.events:
                            if grant["action"] == "extend" and grant["approval"] == e.get("permit"):
                                self.gaps.update((k, self.piece, e["snapshot"]) for k in grant["ids"])
                    for pair, snap in list(self.done.items()):
                        if pair[1] != self.piece or snap == e["snapshot"]:
                            continue
                        batch = next((b for b in self.events if b["action"] == "batch"
                                      and b["batch"] == e["batch"]), None)
                        if (e.get("version") != 3 and e["role"] == "verify"
                                and batch and batch["snapshot"] == snap):
                            self.done[pair] = e["snapshot"]
                        else:
                            del self.done[pair]
                if action == "report" and "brief" in e:
                    require(e.get("version") == 3 and consumed(self.events, e) and all(
                        u.get("brief") == e["brief"] for u in self.events
                        if u["action"] == "use" and u["token"] == e["token"]), "Missing frozen dispatch")
                    expected = assessment(e, file, rows, self.events)
                    require(all(e[k] == v for k, v in expected.items()), "Changed obligation verdicts")
                    self.credit(e)
                elif action == "report" and "fulfills" in e:
                    require(e.get("version") != 3, "No frozen assignment")
                    require(consumed(self.events, e)
                            and proof(e, e["fulfills"], file, rows, self.owners, self.events) == e["sha256"],
                            "Invalid scoped review evidence")
                    for key in e["fulfills"]:
                        self.done[key, self.piece] = e["snapshot"]
            elif "piece" in e or "fulfills" in e or action == "seal":
                raise ValueError("Missing scope registration")
            self.events.append(e)
        if self.piece:
            for key, recorded in local_at.items():
                openings = [i for i, line in enumerate(lines, 1) if re.match(rf"^Finding {key}\s*\|\s*open\s*\|", line)]
                sources = [e for e in self.events if e["action"] == "report" and key in e["ids"]]
                if len(sources) != 1 or len(openings) != 1 or openings[0] < recorded:
                    del self.local_findings[key]
            self.modified = {line.split()[1] for line in lines[self.number:] if line.startswith("Finding F")}
            for e in self.events:
                if e["action"] == "report" and e.get("piece"):
                    require(not set(e["ids"]).intersection(self.owners), "Record code defects under distinct IDs")

    def declare(self, deadlines, lines):
        self.deadlines = deadlines
        self.milestones = deadlines["triggers"]
        self.original_points = {point(v[2]) for k, v in required_waits(lines).items() if k not in self.invalid}

    def known_points(self):
        return known_points(self.pieces.values(), self.deadlines["points"]) | self.original_points

    def corrections(self):
        return {key for key, piece in self.failed if piece == self.piece}

    def credit(self, report):
        for key, verdict in report["outcomes"].items():
            pair = key, self.piece
            if verdict == "resolved":
                self.done[pair] = report["snapshot"]
                self.failed.discard(pair)
            else:
                self.done.pop(pair, None)
                self.failed.add(pair)
            if report.get("role") == "gap":
                self.gaps.add((key, self.piece, report["snapshot"]))
        for key in report.get("brief", {}).get("unchanged", {}).keys() - report["outcomes"].keys():
            self.done[key, self.piece] = report["snapshot"]

    def brief(self, role, snapshot, assigned, unchanged, changes, policy):
        require(isinstance(assigned, list) and len(set(assigned)) == len(assigned)
                and isinstance(unchanged, dict) and all(present(v) for v in unchanged.values()),
                "Invalid assignment or impact")
        cases, baseline = {}, None
        if role == "verify":
            batch = next(e for e in reversed(self.events) if e["action"] == "batch"
                         and e["stage"] == "code" and self.local(e))
            cases, baseline = batch["cases"], batch["snapshot"]
            prior = {k for (k, p), snap in self.done.items() if p == self.piece and snap == baseline}
            require(set(unchanged) <= prior and (not unchanged or present(changes))
                    and baseline != snapshot, "Identify the changed inputs and only unaffected prior proof")
            required = (prior - unchanged.keys()) | self.corrections()
            require(not assigned or set(assigned) == required, "Recheck all affected obligations")
            assigned = sorted(required)
        else:
            require(role in ("contract", "execution", "gap") and not unchanged and not changes,
                    "Only delta verification can carry evidence")
            pending = self.pending(self.piece, snapshot)
            if role == "gap":
                require(not assigned or set(assigned) == set(pending), "Gap must cover every pending obligation")
                assigned = sorted(pending)
            require(set(assigned) <= pending.keys() - self.corrections(), "Invalid obligation assignment")
        criteria = {k: self.owners[k][self.piece] for k in assigned}
        return dict(criteria=criteria, cases=cases, plans=list(self.plans), role=role, piece=self.piece,
                    baseline=baseline, snapshot=snapshot, unchanged=unchanged, changes=changes, policy=policy)

    def invalidate(self, piece):
        """Keep spending and role history, retire dependent receipts and seals."""
        self.cutoff[piece] = len(self.events) + 1
        self.gaps = {entry for entry in self.gaps if entry[1] != piece}
        if piece in self.sealed:
            self.previous[piece] = self.sealed.pop(piece)
        self.done = {pair: snap for pair, snap in self.done.items() if pair[1] != piece}

    def recover_rows(self, action, spec, snapshot, file, rows):
        """Credit an intact historical assignment or recover only missing proof on the same candidate."""
        sources = [(i, e) for i, e in enumerate(self.events) if e["action"] == "report"
                   and e["token"] == spec.get("token") and e.get("piece") == self.piece and e["stage"] == "code"]
        require(self.active and len(sources) == 1, "Name one consumed review on this PR")
        i, source = sources[0]
        require(source["snapshot"] == snapshot and consumed(self.events[:i], source)
                and i >= self.cutoff.get(self.piece, 0)
                and not any(e["action"] in ("revise-scopes", "activate", "reserve", "report", "batch",
                                            "credit-report", "supplement", "amend")
                            for e in self.events[i + 1:]), "Reconcile later activity or changed inputs first")
        if action == "credit-report":
            require(set(spec) == {"token", "sha256"} and source["role"] == "gap"
                    and "version" not in source and "fulfills" not in source and source.get("permit"),
                    "Only an uncredited historical gap qualifies")
            grants = [e for e in self.events[:i] if e["action"] == "extend" and e["kind"] == "gap"
                      and e["approval"] == source["permit"] and e.get("piece") == self.piece
                      and e["stage"] == "code" and e["snapshot"] == snapshot]
            keys = self.pending(self.piece, snapshot)
            require(keys and not self.corrections() and len(grants) == 1 and grants[0]["ids"] == sorted(keys)
                    and sum(e.get("permit") == source["permit"] for e in self.events[:i]) == 1,
                    "Cannot establish the original complete assignment")
            name = source["evidence"]
            body, sha = file(name)
            require(sha == spec["sha256"] == source.get("sha256", sha)
                    and not body.startswith("Independent review | "), "Compare the retained independent original")
        else:
            keys = {k for k, v in source.get("outcomes", {}).items() if v == "unverified"}
            require(keys and keys <= self.corrections() and set(spec) == {"token", "evidence"}
                    and present(spec["evidence"]), "Only unresolved evidence gaps can be supplemented")
            name = spec["evidence"]
            body, sha = file(name)
            require(body.startswith(f"Supplement | {source['token']} | {snapshot}\n")
                    and name != source["evidence"], "Bind the supplement to the unchanged review")
        require(all(e is source or (e.get("evidence") != name and e.get("sha256") != sha)
                    for e in self.events), "Evidence already assigned")
        outcomes = reviewed_rows(body, rows, {}, keys)
        require(action == "credit-report" or all(v == "resolved" for v in outcomes.values()),
                "Missing independent confirmation")
        return dict(outcomes=outcomes, sha256=sha, evidence=name)

    def change(self, action, spec, lines, file, rows, snapshot):
        require(self.piece and not any(line.startswith("Phase 9: completed ") for line in lines),
                "Need a registered, unfinished ticket")
        data = dict(spec=spec, snapshot=snapshot)
        if action in ("credit-report", "supplement"):
            data.update(self.recover_rows(action, spec, snapshot, file, rows))
        elif action == "declare-deadlines":
            require(set(spec) == {"deadlines"} and self.deadlines is None, "Deadlines already declared")
            waits = {k: v for k, v in required_waits(lines).items() if k not in self.invalid}
            validate_deadlines(spec["deadlines"], self.pieces.values(), waits, self.external, self.milestones)
        elif action == "resolve-external":
            require(set(spec) == {"id", "evidence"} and spec["id"] in self.external
                    and present(spec["evidence"]), "Name one outstanding external obligation")
            key, name = spec["id"], spec["evidence"]
            share = self.external[key]
            body, sha = file(name)
            fields = body.splitlines()
            header = fields[0].split(" | ") if fields else []
            require(len(header) == 5 and header[:3] == ["Independent review", share["ticket"], share["due"]]
                    and all(present(field) and field.strip().lower() not in ("author", "self", "unknown", "none")
                            for field in header[3:])
                    and len(fields) == 3 and fields[1] == share["criterion"] and rows(body) == {key: "resolved"},
                    "Need an independent external verdict for the exact ticket, milestone, revision and criterion")
            require(all(e.get("evidence") != name and e.get("sha256") != sha for e in self.events
                        if e["action"] in ("report", "resolve-external")), "Evidence already registered")
            data.update(evidence=name, sha256=sha)
        else:
            require(set(spec) == {"after", "add", "split", "plan"} and spec["after"] in self.order
                    and isinstance(spec["split"], dict) and present(spec["plan"]), "Invalid amendment")
            source, item = spec["after"], spec["add"]
            require(isinstance(item, dict) and set(item) == {"id", "work", "base", "target"}
                    and all(present(v) for v in item.values()) and identifier(item["id"])
                    and point(item["id"]) not in set(map(point, self.order))
                    and all(point(item["work"]) != point(i["work"]) for i in self.pieces.values()),
                    "Supply one distinct new PR")
            index = self.order.index(source)
            started = set(self.paused) | set(self.sealed) | set(self.previous) | {self.piece}
            require(started.isdisjoint(self.order[index + 1:]), "Cannot reorder started work")
            if self.deadlines is not None:
                require(point(item["id"]) not in set(map(point, self.deadlines["points"])),
                        "PR duplicates an existing milestone")
            plan, sha = file(spec["plan"])
            require(plan.strip() and sha != self.mapping["plan_hash"]
                    and not any(e["action"] == "revise-scopes" and e["plan_hash"] == sha for e in self.events),
                    "Retain a distinct amendment plan")
            if spec["split"]:
                require(source not in started or (self.active and source == self.piece
                        and source not in self.previous and not any(
                            e["action"] == "reserve" and e["stage"] == "code"
                            and e.get("piece", self.order[0]) == source for e in self.events)),
                        "Cannot split reviewed work")
            for key, part in spec["split"].items():
                original = self.owners.get(key, {}).get(source)
                require(original and isinstance(part, dict) and present(part.get("keep"))
                        and present(part.get("add")) and point(part["keep"]) != point(part["add"])
                        and point(part["add"]) != point(original)
                        and re.search(rf"\b{key}\b", plan)
                        and not any(line.startswith("Finding " + key + " |") for line in lines[self.number:]),
                        "Keep the original unfinished obligation and name a distinct additional share")
                if set(part) == {"keep", "add"}:
                    require(part["keep"] == original, "Redistribution needs a coverage map")
                else:
                    coverage = part.get("coverage")
                    require(set(part) == {"original", "coverage", "keep", "add"} and part["original"] == original
                            and (source != self.order[0] or (not self.events[0].get("spent")
                                 and "code" not in self.events[0].get("covered", [])))
                            and (key, source) not in self.done
                            and (key, source) not in self.failed and isinstance(coverage, list)
                            and all(isinstance(row, list) and len(row) == 2 and present(row[0])
                                    and row[1] in ("keep", "add") for row in coverage)
                            and {row[1] for row in coverage} == {"keep", "add"}
                            and " ".join(row[0] for row in coverage) == original,
                            "Account for the entire original criterion without moving deadlines")
            data["plan_hash"] = sha
        data["digest"] = hashlib.sha256(json.dumps([action, lines, data], sort_keys=True).encode()).hexdigest()
        return data

    def pending(self, piece, snapshot=None):
        return {k: parts[piece] for k, parts in self.owners.items() if piece in parts
                and ((k, piece) not in self.done or (snapshot and self.done[k, piece] != snapshot))}

    def moved_due(self, points):
        """An explicit original deadline still covers work divided among new owners."""
        reached = set(map(point, points))
        due = []
        for key, source in self.redistributed:
            if point(source) in reached:
                stack = [source]
                while stack:
                    for child in self.redistributed.get((key, stack.pop()), ()):
                        if key in self.pending(child):
                            due.append(f"{key} ({child})")
                        stack.append(child)
        return due

    def due(self, points):
        reached = set(map(point, points))
        return [f"{k} ({p})" for p in self.order if point(p) in reached for k in self.pending(p)]

    def local(self, event):
        if event["action"] == "start" or event.get("stage") == "plan":
            return True
        if event["action"] == "amend" and "piece" not in event:
            return True
        return event.get("piece", self.order[0]) == self.piece
