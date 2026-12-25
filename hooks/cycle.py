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
    return {k: origins[k] for k, v in states.items() if v == "selected" or (v == "open" and k in blockers)}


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

        def append(event, lines=()):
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
                require(events and not any(e.get("approval") == args["approval"] for e in events),
                        "Missing scope or reused decision")
                previous = next(e for e in reversed(events) if e["action"] in ("start", "amend"))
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
        snap = snapshot(root, start)
        origins = findings(text)
        active = set(origins)

        def history(action_name, **filters):
            return [e for e in events if e["action"] == action_name and all(e.get(k) == v for k, v in filters.items())]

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
        spent = len(history("batch", stage=stage)) + (start["spent"] if stage == "code" else 0)
        control = next((e for e in reversed(events) if e["action"] in ("stop", "resume")), {})
        if action == "status":
            return dict(scope=start["scope"], risk=start["risk"], roles=start["roles"], pending=pending(),
                        snapshot=snap, active=sorted(active), spent=spent, limit=start["limit"],
                        stale=[c["name"] for c in start["checks"] if not fresh(c)],
                        stopped=control if control.get("action") == "stop" else {}, batch=batch, result=result)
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
            require(snapshot(root, start, check) == before, "Validation changed its inputs")
            record = append(dict(action="run", name=check["name"], inputs=before, content=content, exit=code))
            require(code == 0, "Validation failed")
            return record
        if action == "scan":
            required(args, "evidence")
            skip = not start["roles"]["code"] and not history("scan")
            return append(dict(action=action, snapshot=snap, evidence=args["evidence"]),
                          ["Review IDs | none"] if skip else [])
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
            require(not any(e.get("approval") == args["approval"] for e in events), "Decision already used")
            return append(dict(action="recover", token=slot["token"], stage=slot["stage"],
                               batch=slot["batch"], lost=lost, approval=args["approval"], reason=args["reason"]))
        if action == "stop":
            required(args, "reason")
            return append(dict(action=action, reason=args["reason"], ids=sorted(active), snapshot=snap))
        if action == "extend":
            required(args, "approval", "reason")
            require(not any(e.get("approval") == args["approval"] for e in events), "Decision already used")
            require(args.get("ids") == sorted(active), "Approval must name exact outstanding IDs")
            require(not pending(), "Recover the pending report first")
            require(args.get("kind") in ("batch", "blind", "gap", "resume"), "Invalid extension")
            return append(dict(action=action, stage=stage, kind=args["kind"], approval=args["approval"],
                               reason=args["reason"], ids=sorted(active), snapshot=snap))

        def permit(kind):
            item = latest("extend", kind=kind, stage=stage)
            require(item and item["snapshot"] == snap and item["ids"] == sorted(active)
                    and not any(e.get("permit") == item["approval"] for e in events), "Need fresh approval")
            return item["approval"]

        if action == "resume":
            require(control.get("action") == "stop", "No stop to resume")
            return append(dict(action=action, permit=permit("resume")))
        if control.get("action") == "stop" and action != "report":
            raise ValueError("Stopped: " + control["reason"])
        if action == "batch":
            prior = latest("report", stage=stage)
            if stage == "code" and (prior or stage in start["covered"]) and not abandoned:
                require((prior or start)["snapshot"] == snap, "Reconcile uncovered changes before fixes")
            require(not pending() and complete(stage) and not unfinished, "Complete existing reviews first")
            if stage == "plan":
                require(start["roles"]["plan"], "No routed plan review")
            cases = args.get("cases")
            require(isinstance(cases, dict) and cases and set(cases) == actionable, "Freeze all and only actionable IDs")
            required(cases, *cases)
            if spent >= start["limit"]:
                approval = permit("batch")
            elif spent:
                required(args, "approval")
                require(not any(e.get("approval") == args["approval"] for e in events), "Fresh ID decision required")
                approval = args["approval"]
            else:
                approval = None
            return append(dict(action=action, stage=stage, batch=secrets.token_hex(8), cases=cases,
                               snapshot=snap, permit=approval, approval=approval))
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
                if role in start["roles"]["code"] and not history("reserve", stage="code"):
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
                require(actionable == set(batch["cases"]), "Batch membership changed")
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
                approval = permit(role)
            elif not replaces:
                require(role in missing_roles(stage), "Outside approved route")
                require(not latest("reserve", stage=stage, role=role), "Already reserved")
                prior = latest("reserve", stage=stage)
                if not prior and stage in start["covered"]:
                    prior = start
                require(not prior or prior["snapshot"] == snap, "Review inputs changed")
                require(not history("batch", stage=stage) or (start["action"] == "amend" and not unfinished
                        and role not in events[0]["roles"][stage]), "Discovery closed")
            plan_digest = None
            if stage == "plan":
                plan_digest = args.get("plan_digest", "")
                require(re.fullmatch(r"[a-f0-9]{64}", plan_digest), "Supply the plan and contract digest")
                prior = latest("reserve", stage="plan")
                if prior and role in start["roles"]["plan"]:
                    require(prior["plan_digest"] == plan_digest, "Plan changed during review")
                if prior and role == "verify" and not replaces:
                    require(prior["plan_digest"] != plan_digest, "No plan delta")
            return append(dict(action=action, stage=stage, role=role, token=secrets.token_hex(16),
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
                return append(dict(action=action, token=token))
            required(args, "evidence")
            require(len(used) > len(retries), "Dispatch missing")
            ids = args.get("ids")
            require(isinstance(ids, list) and all(re.fullmatch(r"F\d+", k) for k in ids), "Supply report inventory")
            lines = ["Review IDs | " + (" ".join(ids) or "none")]
            report = dict(slot, action="report", ids=ids, evidence=args["evidence"])
            failed = False
            if slot["role"] == "verify":
                frozen = latest("batch", batch=slot["batch"])["cases"]
                verdicts, proof = args.get("verdicts", {}), args.get("proof", {})
                require(set(verdicts) == set(proof) == set(frozen), "Missing or extra verdicts")
                required(proof, *frozen)
                for key, verdict in verdicts.items():
                    require(verdict in ("resolved", "partial", "open", "regressed", "unverified"), "Unknown verdict")
                    require(not re.search(r"[|\r\n]", proof[key]), "Use single-line evidence")
                    if verdict == "resolved":
                        lines.append(f"Finding {key} | fixed | {proof[key]} | verified by {token} @ {snap}")
                    else:
                        failed = True
                report.update(verdicts=verdicts, proof=proof)
            append(report, lines)
            if failed or args.get("blocker"):
                append(dict(action="stop", reason="Incomplete verification or regression", ids=ids, snapshot=snap))
            return report
        if action == "evidence":
            kinds = args.get("kinds", ["suite"])
            for kind in kinds:
                checks = [c for c in start["checks"] if c["kind"] == kind]
                require(checks and all(fresh(c) for c in checks), "Missing proof: " + kind)
            return dict(verified=kinds)
        require(action in ("ready", "publish", "ship"), "Unknown action")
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
        error = GATE["check_ledgers"](path)
        require(not error, error)
        validate()
        candidate = latest("report", stage="code")
        if candidate or "code" in start["covered"]:
            require((candidate or start)["snapshot"] == snap, "Unreviewed changes")
        if action == "ready":
            return dict(ready=True, snapshot=snap)
        require(not scan_secrets(root, start["base"]), "Possible secret in outgoing changes or local state")
        require(not git(root, "status", "--porcelain", "--untracked-files=all"), "Unpublished local changes")
        head = revision(root, "HEAD")
        if action == "publish":
            required(args, "approval", "command")
            require(not any(e.get("approval") == args["approval"] for e in events), "Publication approval already used")
            points = {start["base"], start["base"].split("/", 1)[-1], *args.get("due", [])}
            for key, ticket, due, _ in GATE["waiting_findings"](path):
                require(not any(GATE["same_point"](due, p) for p in points), "Due: " + key)
            return append(dict(action=action, token=secrets.token_hex(16), head=head, snapshot=snap,
                               approval=args["approval"], command=args["command"]))
        required(args, "token", "command")
        grant = latest("publish", token=args["token"])
        require(grant and not latest("ship", token=grant["token"]) and grant["snapshot"] == snap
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
