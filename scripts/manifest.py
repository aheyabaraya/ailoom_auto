#!/usr/bin/env python3
"""Version manifest: one CSV row per unit, so no change to any file goes out without a version.

Usage:
  python3 scripts/manifest.py --write            # rehash every unit; raise the patch version of a changed unit
                                                 # and add a changelog entry to fill in
  python3 scripts/manifest.py --check            # exit 1 when the CSV does not match the files, or a changelog
                                                 # entry is still the placeholder
  python3 scripts/manifest.py --check --base REF # also exit 1 when a unit changed since the merge base with REF
                                                 # and its version did not rise

Units: every package in catalog.json (version in catalog.json, log in the package CHANGELOG.md) and the
repository itself (version in VERSION, log in CHANGELOG.md), which covers the rules, docs, wiki, templates,
scripts, tests, and workflows. Prose cannot all be reviewed by eye, so any byte change counts.
Not hashed: changelogs, VERSION, catalog.json, manifest.csv, and the generated pages in docs/ (they follow
from the units). Pattern taken from the team's seat manifest.
"""
import csv
import datetime as dt
import hashlib
import io
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
MANIFEST = "manifest.csv"
COLUMNS = ["unit", "kind", "path", "files", "content_hash", "version"]
KINDS = {"skill": "skills", "automation": "automations"}
REPO_PATHS = ["AGENTS.md", "README.md", "CONTRIBUTING.md", "LICENSE", ".gitignore", "docs/TREE.md", "docs/WRITING.md",
              "wiki", "templates", "scripts", "tests", "shared", ".github", "posts", "skills", "automations"]
NOT_HASHED = re.compile(r"(^|/)CHANGELOG\.md$|^VERSION$|^catalog\.json$|^manifest\.csv$|^docs/.*\.html$|__pycache__|\.pyc$")
PLACEHOLDER = "- TODO: say what changed"
TOP = re.compile(r"^## (\d+\.\d+\.\d+)[^\n]*\n+((?:- .*\n?)*)", re.M)


def tracked():
    r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--cached", "--others", "--exclude-standard"],
                       capture_output=True, text=True)
    return sorted(p for p in r.stdout.splitlines() if (ROOT / p).is_file())


def digest(paths):
    lines = [f"{p} {hashlib.sha256((ROOT / p).read_bytes()).hexdigest()}" for p in paths]
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


def units():
    """(unit, kind, path, files, version_source) for the repository and each package."""
    files = [p for p in tracked() if not NOT_HASHED.search(p)]
    catalog = json.loads((ROOT / "catalog.json").read_text())
    pkg_dirs = {}
    for pkg in catalog["packages"]:
        pkg_dirs[pkg["id"]] = (pkg["kind"], f"{KINDS[pkg['kind']]}/{pkg['id']}")
    owned = set()
    out = []
    for pid, (kind, folder) in sorted(pkg_dirs.items()):
        mine = [p for p in files if p.startswith(folder + "/")]
        owned.update(mine)
        out.append((pid, kind, folder, mine))
    repo = [p for p in files if p not in owned and any(p == r or p.startswith(r + "/") for r in REPO_PATHS)]
    out.insert(0, ("repository", "repository", ".", repo))
    return out


def version_of(unit):
    if unit == "repository":
        return (ROOT / "VERSION").read_text().strip()
    return next(p["version"] for p in json.loads((ROOT / "catalog.json").read_text())["packages"] if p["id"] == unit)


def log_path(unit, folder):
    return ROOT / ("CHANGELOG.md" if unit == "repository" else f"{folder}/CHANGELOG.md")


def bump(v):
    a, b, c = (int(x) for x in v.split("."))
    return f"{a}.{b}.{c + 1}"


def newer(a, b):
    return tuple(int(x) for x in a.split(".")) > tuple(int(x) for x in b.split("."))


def set_version(unit, folder, new):
    if unit == "repository":
        (ROOT / "VERSION").write_text(new + "\n")
    else:
        cat = json.loads((ROOT / "catalog.json").read_text())
        for p in cat["packages"]:
            if p["id"] == unit:
                p["version"] = new
        (ROOT / "catalog.json").write_text(json.dumps(cat, indent=2, ensure_ascii=False) + "\n")
    log = log_path(unit, folder)
    text = log.read_text() if log.exists() else "# Changelog\n\n"
    head, _, rest = text.partition("\n## ")
    entry = f"## {new} ({dt.date.today().isoformat()})\n\n{PLACEHOLDER}\n\n"
    log.write_text(head.rstrip("\n") + "\n\n" + entry + (("## " + rest) if rest else ""))


def rows_now():
    return [{"unit": u, "kind": k, "path": f, "files": len(fs), "content_hash": digest(fs), "version": version_of(u)}
            for u, k, f, fs in units()]


def parse(text):
    return list(csv.DictReader(io.StringIO(text)))


def render(rows):
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=COLUMNS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue()


def existing():
    p = ROOT / MANIFEST
    return {r["unit"]: r for r in parse(p.read_text())} if p.exists() else {}


def write():
    before = existing()
    for u, k, folder, fs in units():
        old = before.get(u)
        if old and old["content_hash"] != digest(fs) and old["version"] == version_of(u):
            set_version(u, folder, bump(version_of(u)))
            print(f"{u}: changed, version raised to {version_of(u)}; write the changelog line in {log_path(u, folder).relative_to(ROOT)}")
    (ROOT / MANIFEST).write_text(render(rows_now()))
    print(f"manifest written ({len(rows_now())} units)")


def problems(base=None):
    errors = []
    have = existing()
    if not have:
        return [f"{MANIFEST} is missing. Run python3 scripts/manifest.py --write"]
    now = {r["unit"]: r for r in rows_now()}
    for u in sorted(set(now) - set(have)):
        errors.append(f"{u}: no row in {MANIFEST}. Run python3 scripts/manifest.py --write")
    for u in sorted(set(have) - set(now)):
        errors.append(f"{u}: row in {MANIFEST} has no unit")
    for u, row in now.items():
        old = have.get(u)
        if old and (old["content_hash"] != row["content_hash"] or old["version"] != row["version"]):
            errors.append(f"{u}: {MANIFEST} is stale. Run python3 scripts/manifest.py --write")
        folder = row["path"]
        log = log_path(u, folder)
        top = TOP.search(log.read_text()) if log.exists() else None
        if not top or top.group(1) != row["version"]:
            errors.append(f"{log.relative_to(ROOT)}: the top entry must be ## {row['version']}")
        elif not top.group(2).strip() or PLACEHOLDER in top.group(2):
            errors.append(f"{log.relative_to(ROOT)}: write what changed in {row['version']} (replace the TODO line)")
    if errors or base is None:
        return errors
    mb = subprocess.run(["git", "-C", str(ROOT), "merge-base", base, "HEAD"], capture_output=True, text=True)
    if mb.returncode != 0:
        return [f"cannot find a merge base with {base}"]
    shown = subprocess.run(["git", "-C", str(ROOT), "show", f"{mb.stdout.strip()}:{MANIFEST}"], capture_output=True, text=True)
    if shown.returncode != 0:
        return []
    for old in parse(shown.stdout):
        new = have.get(old["unit"])
        if not new:
            continue
        if newer(old["version"], new["version"]):
            errors.append(f"{old['unit']}: version went down from {old['version']} to {new['version']}")
        elif new["content_hash"] != old["content_hash"] and not newer(new["version"], old["version"]):
            errors.append(f"{old['unit']}: files changed but the version is still {new['version']}. Run python3 scripts/manifest.py --write")
    return errors


def main(argv):
    base = argv[argv.index("--base") + 1] if "--base" in argv and argv.index("--base") + 1 < len(argv) else None
    if "--write" in argv:
        write()
        return 0
    if "--check" in argv:
        errors = problems(base)
        if errors:
            print("manifest failed:\n  " + "\n  ".join(errors))
            return 1
        print(f"manifest ok ({len(rows_now())} units)")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
