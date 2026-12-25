"""Read startup context without shell evaluation or filtered file searches."""
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

CONFIG = Path(".n2i-dev-cycle/config")
SKIP = {".git", ".n2i-dev-cycle", ".worktrees", "node_modules"}
COMMANDS = ("BACKEND_VALIDATE_CMD", "FRONTEND_VALIDATE_CMD", "E2E_CMD")


def project_root(cwd="."):
    result = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=cwd, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    return Path(result.stdout.rstrip("\n")) if not result.returncode else Path(cwd).resolve()


def children(folder):
    for path in folder.iterdir():
        if path.name not in SKIP and path.is_dir() and not path.is_symlink() and not (path / ".git").exists():
            yield path


def local_file(root, path):
    return path.is_file() and path.resolve().is_relative_to(root.resolve())


def config_path(root):
    """Root wins. A legacy child/.n2i-dev-cycle/config is at find depth three."""
    root = Path(root)
    direct = root / CONFIG
    if direct.is_file():
        if not local_file(root, direct):
            raise ValueError("Config outside repository")
        return direct
    matches = [d / CONFIG for d in children(root) if local_file(root, d / CONFIG)]
    if len(matches) > 1:
        raise ValueError("Multiple configs. Select the intended project root first.")
    return matches[0] if matches else direct


def config(path):
    """Accept assignment files and existing quoted shell snippets as data only."""
    values = {}
    if not path.is_file():
        return values
    for number, line in enumerate(path.read_text().splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        match = re.fullmatch(r"(?:export\s+)?([A-Z][A-Z0-9_]*)\s*=\s*(.*)", line)
        if not match:
            raise ValueError(f"Expected KEY=value on config line {number}")
        key, value = match.groups()
        # Preserve inner quotes in cd "$FRONTEND" && ... and # inside quoted values.
        value = re.sub(r"""('(?:[^']*)'|"(?:\\.|[^"\\])*"|\\.)|(?:^|\s+)#.*$""",
                       lambda m: m[1] or "", value).strip()
        if value.startswith(("'", '"')):
            parts = shlex.split(value)
            if len(parts) == 1:
                value = parts[0]
        values[key] = value
    return values


def migration_doc(root, name):
    if not name:
        return "none"
    target = Path(name)
    if target.is_absolute() or ".." in target.parts:
        raise ValueError("MIGRATION_DOC must be repo-relative")
    if local_file(root, root / target):
        return str(target)
    if len(target.parts) != 1:
        return "none"
    folders = list(children(root))
    matches = []
    for depth in (2, 3):
        matches.extend(d / name for d in folders if local_file(root, d / name))
        if depth == 2:
            folders = [child for d in folders for child in children(d)]
    if len(matches) > 1:
        return "ambiguous"
    return str(matches[0].relative_to(root)) if matches else "none"


def database(root, pinned):
    if pinned not in ("", "auto", "postgres", "sqlserver"):
        raise ValueError("Invalid DB_ENGINE")
    migrators, packages = set(), set()
    for folder, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP | {"old", "bin", "obj"}
                   and not (Path(folder) / d / ".git").exists()]
        for name in names:
            if not name.endswith((".cs", ".csproj")):
                continue
            path = Path(folder) / name
            if path.is_symlink():
                continue
            text = path.read_text(errors="replace")
            if name.endswith(".cs"):
                if re.search(r"PostgresqlDatabase\(|UseNpgsql", text):
                    migrators.add("postgres")
                if re.search(r"SqlServerDatabase\(|\.SqlDatabase\(|UseSqlServer", text):
                    migrators.add("sqlserver")
            else:
                if re.search(r"Npgsql\.EntityFrameworkCore|dbup-postgresql", text, re.I):
                    packages.add("postgres")
                if re.search(r"EntityFrameworkCore\.SqlServer|dbup-sqlserver", text, re.I):
                    packages.add("sqlserver")
    signals = migrators or packages
    detected = next(iter(signals)) if len(signals) == 1 else None
    source = ("migrator" if migrators else "pkg") if detected else "default"
    if pinned and pinned != "auto":
        return dict(DB_ENGINE=pinned, DB_SOURCE="config", DB_DETECTED=detected,
                    DB_CONFIRM=bool(signals and signals != {pinned}))
    return dict(DB_ENGINE=detected or "postgres", DB_SOURCE=source,
                DB_DETECTED=detected, DB_CONFIRM=not detected)


def context(root):
    try:
        path = config_path(root)
    except ValueError as error:
        return dict(CONFIG="ambiguous", reason=str(error))
    settings = config(path)
    result = dict(ROOT=str(root), CONFIG=str(path.relative_to(root)) if path.is_file() else "none",
                  MIGRATION_DOCS=migration_doc(root, settings.get("MIGRATION_DOC")),
                  FORGE_OVERRIDE=settings.get("FORGE") or "unset")
    result.update(database(root, settings.get("DB_ENGINE", "")))
    defaults = dict(CODEX="off", CODEX_FALLBACK="wait", REVIEW_ROUNDS_MAX="1", AGY="off",
                    AGY_MODEL="gemini-4-hydrogen-medium")
    for key in ("BRANCH_PREFIX", "DEFAULT_SCOPE", "BACKEND_STANDARDS", "FRONTEND_STANDARDS",
                "MIGRATION_STANDARDS", "REVIEW_READ", "REVIEW_CHECKLIST", *defaults):
        result[key] = settings.get(key) or defaults.get(key, "unset")
    for key in COMMANDS:
        result[key] = "set" if settings.get(key) else "unset"
    return result


if __name__ == "__main__":
    try:
        print(json.dumps(context(project_root()), sort_keys=True))
    except (OSError, ValueError) as error:
        sys.exit(str(error))
