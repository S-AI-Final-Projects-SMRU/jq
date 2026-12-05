#!/usr/bin/env python3
"""R07-T008: check the `files` object in an exercise's .meta/config.json.

Usage:  python3 tools/course_checks/r07-t008.py [EXERCISE_DIR] [--json]

EXERCISE_DIR defaults to exercises/practice/pascals-triangle. It is read
only; nothing is written.

Every path listed under `files` is checked, role by role. The checker
reads the JSON instead of guessing filenames:

  - `files` is an object, and every role in it is a list of strings
  - `solution`, `test` and `example` (or `exemplar`) are present and
    non-empty; these are the three bin/validate_one_exercise reads
  - each path is relative, has no `..` component, and still resolves
    inside the exercise directory once symlinks are followed
  - each path names an existing regular file

Exit code 0 if every check passes, 1 if any fails, 2 if the config cannot
be read at all. Each problem has a short code (missing-file,
outside-exercise, ...) so tests can check the reason, not just the exit
code.
"""

import argparse
import json
import sys
from pathlib import Path, PurePosixPath

REPO = Path(__file__).resolve().parents[2]
DEFAULT = REPO / "exercises/practice/pascals-triangle"
REQUIRED = ("solution", "test")          # plus example or exemplar
KNOWN_ROLES = ("solution", "test", "example", "exemplar", "editor", "invalidator")


def check_config(exercise: Path) -> dict:
    """Return {"ok": bool, "files": [...], "problems": [{"code", "role", "path", "detail"}]}."""
    exercise = Path(exercise)
    root = exercise.resolve()
    problems, files = [], []

    def problem(code, role=None, path=None, detail=""):
        problems.append({"code": code, "role": role, "path": path, "detail": detail})

    config_path = exercise / ".meta/config.json"
    try:
        config = json.loads(config_path.read_text())
    except (OSError, json.JSONDecodeError) as e:
        problem("config-unreadable", detail=f"{config_path}: {e}")
        return {"ok": False, "files": files, "problems": problems}

    roles = config.get("files")
    if not isinstance(roles, dict):
        problem("files-not-object", detail="config.json has no `files` object")
        return {"ok": False, "files": files, "problems": problems}

    for role in REQUIRED:
        if not roles.get(role):
            problem("missing-role", role, detail=f"`files.{role}` is missing or empty")
    if not (roles.get("example") or roles.get("exemplar")):
        problem("missing-role", "example", detail="neither `files.example` nor `files.exemplar` is set")

    for role, paths in roles.items():
        if role not in KNOWN_ROLES:
            problem("unknown-role", role, detail=f"`files.{role}` is not a role the track tools read")
        if not isinstance(paths, list) or not all(isinstance(p, str) for p in paths):
            problem("not-a-list-of-strings", role, detail=f"`files.{role}` must be a list of strings")
            continue
        for rel in paths:
            entry = {"role": role, "path": rel, "ok": False}
            files.append(entry)
            pure = PurePosixPath(rel)
            if rel == "" or pure.is_absolute():
                problem("absolute-or-empty-path", role, rel, "paths must be relative to the exercise directory")
                continue
            if ".." in pure.parts:
                problem("outside-exercise", role, rel, "path contains a `..` component")
                continue
            target = (exercise / rel).resolve()
            if not target.is_relative_to(root):
                problem("outside-exercise", role, rel, f"resolves to {target}, outside {root}")
                continue
            if not target.is_file():
                problem("missing-file", role, rel, f"{exercise.name}/{rel} does not exist")
                continue
            entry["ok"] = True

    return {"ok": not problems, "files": files, "problems": problems}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("exercise", nargs="?", type=Path, default=DEFAULT)
    ap.add_argument("--json", action="store_true", help="print the full report as JSON")
    args = ap.parse_args(argv)

    report = check_config(args.exercise)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for f in report["files"]:
            print(("ok    " if f["ok"] else "BAD   ") + f"{f['role']:<12} {f['path']}")
        for p in report["problems"]:
            where = f" {p['role']}: {p['path']}" if p["path"] is not None else (f" {p['role']}" if p["role"] else "")
            print(f"FAIL  [{p['code']}]{where} - {p['detail']}")
        print("config OK" if report["ok"] else f"{len(report['problems'])} problem(s)")
    if any(p["code"] == "config-unreadable" for p in report["problems"]):
        return 2
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
