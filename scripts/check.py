#!/usr/bin/env python3
"""Repository check for ailoom_auto (public): layout, catalog, sizes, and anything that must not be public.

Usage: python3 scripts/check.py
"""
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
KINDS = {"skill": "skills", "automation": "automations"}
STATUSES = {"draft", "released", "retired"}
NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SKILL_FILES = ("SKILL.md", "SPEC.md", "CHANGELOG.md", "examples", "evals/README.md")
AUTO_FILES = ("README.md", "CHANGELOG.md", "examples", "tests")
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
TOP_VERSION = re.compile(r"^## (\d+\.\d+\.\d+)", re.M)
ALLOWED_LICENSES = {"MIT", "BSD-2-Clause", "BSD-3-Clause", "Apache-2.0", "ISC", "PSF-2.0"}
PIN = re.compile(r"^([A-Za-z0-9_.-]+)==([^\s#]+)", re.M)
SKILL_LINES = 200
MAX_BYTES = 1_000_000
SECRET = re.compile(r"(ghp_|github_pat_|gho_|sk-[A-Za-z0-9]{16}|sk-ant-|AKIA[0-9A-Z]{12}|xox[abp]-|-----BEGIN [A-Z ]*PRIVATE|eyJ[A-Za-z0-9_-]{20}\.)")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@(?!example\.(?:com|org)\b)[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
HANGUL = re.compile("[" + "".join(f"{chr(a)}-{chr(b)}" for a, b in ((0x1100, 0x11FF), (0x3130, 0x318F), (0xAC00, 0xD7AF))) + "]")
LOCAL_PATH = re.compile(r"(/Users/[A-Za-z0-9._-]+|/home/[a-z0-9._-]+/|[A-Za-z]:\\\\Users\\\\)")
WIKILINK = re.compile(r"\[\[([^\]]+)\]\]")
TEXT = {".md", ".py", ".json", ".yml", ".yaml", ".txt", ".csv", ".html", ".toml"}
KOREAN_OK = ("posts/",)


def files():
    r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--cached", "--others", "--exclude-standard"], capture_output=True, text=True)
    return [p for p in r.stdout.splitlines() if (ROOT / p).is_file()]


def main():
    errors = []
    err = errors.append
    tracked = files()

    for rel in tracked:
        p = ROOT / rel
        if pathlib.Path(rel).name.startswith(".env"):
            err(f"{rel}: environment files never go in this repository")
        if p.stat().st_size > MAX_BYTES:
            err(f"{rel}: over 1 MB; keep large files out of the repository")
        if p.suffix in TEXT and rel != "scripts/check.py":  # the check holds the patterns themselves
            text = p.read_text(errors="ignore")
            if SECRET.search(text):
                err(f"{rel}: looks like a secret value")
            if LOCAL_PATH.search(text):
                err(f"{rel}: local machine path {LOCAL_PATH.search(text).group(0)}: use a path relative to the repository")
            if rel.startswith("wiki/") and p.suffix == ".md":
                for link in WIKILINK.findall(text):
                    if not (ROOT / "wiki" / f"{link}.md").exists():
                        err(f"{rel}: wiki link [[{link}]] has no note")
            for m in EMAIL.finditer(text):
                if rel != "LICENSE":
                    err(f"{rel}: email address {m.group(0)}: use example.com addresses in public files")
                    break
            if not rel.startswith(KOREAN_OK) and HANGUL.search(text):
                err(f"{rel}: non-English text outside posts/")
        if p.suffix == ".json":
            try:
                json.loads(p.read_text())
            except ValueError as e:
                err(f"{rel}: invalid JSON ({e})")

    catalog = json.loads((ROOT / "catalog.json").read_text())
    ids = [pkg.get("id") for pkg in catalog["packages"]]
    for dup in {i for i in ids if ids.count(i) > 1}:
        err(f"catalog.json: duplicate id {dup}")
    listed = set()
    for pkg in catalog["packages"]:
        pid, kind = pkg.get("id", ""), pkg.get("kind")
        if kind not in KINDS:
            err(f"catalog.json: {pid}: kind must be skill or automation")
            continue
        if pkg.get("status") not in STATUSES:
            err(f"catalog.json: {pid}: status must be draft, released, or retired")
        if pkg.get("status") == "released" and not pkg.get("released"):
            err(f"catalog.json: {pid}: released packages need a released date")
        parts = pid.split("/")
        if len(parts) != 2 or not all(NAME.match(x) for x in parts):
            err(f"catalog.json: {pid}: id must be <domain>/<name> in kebab-case")
            continue
        folder = ROOT / KINDS[kind] / parts[0] / parts[1]
        listed.add(folder)
        if not folder.is_dir():
            err(f"catalog.json: {pid}: folder {folder.relative_to(ROOT)} is missing")
            continue
        for need in SKILL_FILES if kind == "skill" else AUTO_FILES:
            if not (folder / need).exists():
                err(f"{folder.relative_to(ROOT)}: missing {need}")
        if kind == "skill" and (folder / "SKILL.md").exists():
            text = (folder / "SKILL.md").read_text()
            if not re.match(rf"---\nname: {re.escape(parts[1])}\ndescription: .+\n---", text):
                err(f"{folder.relative_to(ROOT)}/SKILL.md: frontmatter needs name: {parts[1]} and a description")
            if len(text.splitlines()) > SKILL_LINES:
                err(f"{folder.relative_to(ROOT)}/SKILL.md: over {SKILL_LINES} lines")
        if kind == "automation" and not list(folder.glob("*.py")):
            err(f"{folder.relative_to(ROOT)}: no script")
        if not SEMVER.match(str(pkg.get("version", ""))):
            err(f"catalog.json: {pid}: version must be semver like 0.1.0")
        log = folder / "CHANGELOG.md"
        if log.exists():
            top = TOP_VERSION.search(log.read_text())
            if not top or top.group(1) != pkg.get("version"):
                err(f"{folder.relative_to(ROOT)}/CHANGELOG.md: top version must equal the catalog version {pkg.get('version')}")
        deps = {d.get("name", "").lower(): d for d in pkg.get("dependencies", [])}
        for d in deps.values():
            if d.get("license") not in ALLOWED_LICENSES:
                err(f"catalog.json: {pid}: dependency {d.get('name')} has license {d.get('license')!r}; allowed: {', '.join(sorted(ALLOWED_LICENSES))}")
        req = folder / "requirements.txt"
        if req.exists():
            for name, ver in PIN.findall(req.read_text()):
                d = deps.get(name.lower())
                if not d:
                    err(f"{folder.relative_to(ROOT)}/requirements.txt: {name} is not in the catalog's dependencies with its license")
                elif d.get("version") != ver:
                    err(f"{folder.relative_to(ROOT)}: {name} is pinned to {ver} but the catalog says {d.get('version')}")

    for base in KINDS.values():
        for domain in sorted((ROOT / base).iterdir()):
            if not domain.is_dir():
                continue
            if not (domain / "README.md").exists():
                err(f"{domain.relative_to(ROOT)}: missing README.md")
            for pkg in sorted(d for d in domain.iterdir() if d.is_dir()):
                if pkg not in listed:
                    err(f"{pkg.relative_to(ROOT)}: not in catalog.json")

    for post in sorted((ROOT / "posts").rglob("*.md")):
        if post.name == "README.md":
            continue
        text = post.read_text()
        if not text.startswith("---\n") or "## X" not in text or "## Threads" not in text:
            err(f"{post.relative_to(ROOT)}: needs front matter and both ## X and ## Threads sections")

    version = (ROOT / "VERSION").read_text().strip() if (ROOT / "VERSION").exists() else ""
    if not SEMVER.match(version):
        err("VERSION: must hold one semver line like 0.1.0")
    top = TOP_VERSION.search((ROOT / "CHANGELOG.md").read_text()) if (ROOT / "CHANGELOG.md").exists() else None
    if not top or top.group(1) != version:
        err(f"CHANGELOG.md: the top entry must be ## {version}")

    if errors:
        print("check failed:\n  " + "\n  ".join(errors))
        return 1
    print(f"check ok ({len(tracked)} files, {len(catalog['packages'])} packages)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
