#!/usr/bin/env python3
"""Build docs/index.html: the overview page for readers and reviewers.

Usage: python3 scripts/build_site.py [--check]

The page shows how a package moves from idea to post, every package as a node
under its domain, and one toggle per package (and per template) with what it
holds. Graph automations also show their node graph. The output has no dates or
random values, so --check can compare it byte for byte and fail when it is stale.
"""
import html
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "index.html"
MERMAID = "https://cdn.jsdelivr.net/npm/mermaid@11.4.1/dist/mermaid.min.js"
KINDS = {"skill": "skills", "automation": "automations"}

FLOW = """flowchart LR
  I([Idea]) --> P[Package: skill or automation]
  P --> C{check.py and tests pass?}
  C -- no --> P
  C -- yes --> R[Release: version, changelog, catalog]
  R --> S[Overview page rebuilt]
  R --> T[Tag v-VERSION]
  R --> X([Post on X and Threads])"""


def esc(v):
    return html.escape(str(v if v is not None else ""))


def node_id(text):
    return re.sub(r"[^A-Za-z0-9_]", "_", text)


def summary(folder, kind):
    """One sentence: the skill's description, or the README's first paragraph line."""
    if kind == "skill" and (folder / "SKILL.md").exists():
        m = re.search(r"^description: (.+)$", (folder / "SKILL.md").read_text(), re.M)
        if m:
            return m.group(1).strip()
    readme = folder / "README.md"
    if readme.exists():
        for line in readme.read_text().splitlines()[1:]:
            if line.strip() and not line.startswith("#"):
                return line.strip()
    return "No summary yet."


def files_of(folder):
    return sorted(str(p.relative_to(folder)) for p in folder.rglob("*") if p.is_file() and "__pycache__" not in p.parts)


def graph_of(folder):
    """Mermaid and a node table for a graph automation (graph/graph.json, nodes.json, edges.json)."""
    g = folder / "graph"
    if not (g / "nodes.json").exists():
        return None, []
    nodes = json.loads((g / "nodes.json").read_text()).get("nodes", [])
    edges = json.loads((g / "edges.json").read_text()).get("edges", []) if (g / "edges.json").exists() else []
    order = json.loads((g / "graph.json").read_text()).get("order", []) if (g / "graph.json").exists() else []
    lines = ["flowchart LR"]
    for n in nodes:
        label = esc(n["node_id"])
        lines.append(f"  {node_id(n['node_id'])}" + ("{" + label + "}" if n.get("kind") == "judgment" else f"[{label}]"))
    for a, b in zip(order, order[1:]):
        lines.append(f"  {node_id(a)} --> {node_id(b)}")
    for e in edges:
        lines.append(f"  {node_id(e['from'])} -- {esc(e.get('verdict', ''))} --> {node_id(e['to'])}")
    return "\n".join(lines), nodes


def toggle(title, badge, body):
    return f'<details><summary><b>{esc(title)}</b> {badge}</summary><div class="body">{body}</div></details>'


def package_block(pkg):
    kind = pkg.get("kind", "")
    folder = ROOT / KINDS.get(kind, "") / pkg.get("id", "")
    rows = [("Kind", kind), ("Status", pkg.get("status")), ("Version", pkg.get("version")),
            ("Released", pkg.get("released") or "not yet"), ("Runs on", ", ".join(pkg.get("hosts", []))),
            ("Inputs", ", ".join(pkg.get("inputs", []))), ("Outputs", ", ".join(pkg.get("outputs", [])))]
    table = "".join(f"<tr><th>{esc(k)}</th><td>{esc(v)}</td></tr>" for k, v in rows if v)
    deps = pkg.get("dependencies", [])
    dep_html = ("<p><b>Dependencies</b></p><ul>" + "".join(f"<li>{esc(d['name'])} {esc(d['version'])} ({esc(d['license'])})</li>" for d in deps) + "</ul>") if deps else "<p><b>Dependencies</b>: standard library only</p>"
    body = f"<p>{esc(summary(folder, kind))}</p><table>{table}</table>{dep_html}"
    mer, nodes = graph_of(folder) if folder.exists() else (None, [])
    if mer:
        nrows = "".join(f"<tr><td>{esc(n['node_id'])}</td><td>{esc(n.get('kind', 'step'))}</td><td>{esc(', '.join(n.get('context', [])))}</td><td>{esc(n.get('schema', ''))}</td></tr>" for n in nodes)
        body += f'<p><b>Graph</b></p><pre class="mermaid">{mer}</pre><table><tr><th>Node</th><th>Kind</th><th>Model context</th><th>Output schema</th></tr>{nrows}</table>'
    if folder.exists():
        body += "<p><b>Files</b></p><ul class=\"files\">" + "".join(f"<li>{esc(f)}</li>" for f in files_of(folder)) + "</ul>"
    posts = pkg.get("posts", [])
    if posts:
        body += "<p><b>Posts</b></p><ul>" + "".join(f'<li><a href="{esc(u)}">{esc(u)}</a></li>' for u in posts) + "</ul>"
    badge = f'<span class="tag {esc(pkg.get("status"))}">{esc(pkg.get("status"))} {esc(pkg.get("version"))}</span>'
    return toggle(pkg.get("title") or pkg.get("id"), badge, body)


def template_block(kind, folder):
    body = f"<p>Copy this folder to start a {esc(kind)}.</p><ul class=\"files\">" + "".join(f"<li>{esc(f)}</li>" for f in files_of(folder)) + "</ul>"
    return toggle(f"Template: {kind}", '<span class="tag draft">template</span>', body)


def catalog_graph(packages):
    lines = ["flowchart LR", "  R([ailoom_auto])"]
    domains = sorted({p["id"].split("/")[0] for p in packages} | {d.name for d in (ROOT / "skills").iterdir() if d.is_dir()})
    for d in domains:
        lines.append(f"  R --> D_{node_id(d)}[{esc(d)}]")
    for p in packages:
        d, n = p["id"].split("/", 1)
        lines.append(f"  D_{node_id(d)} --> P_{node_id(p['id'])}([{esc(n)} {esc(p.get('version'))}])")
    return "\n".join(lines)


def build():
    catalog = json.loads((ROOT / "catalog.json").read_text())
    packages = sorted(catalog["packages"], key=lambda p: p["id"])
    version = (ROOT / "VERSION").read_text().strip()
    released = sum(1 for p in packages if p.get("status") == "released")
    blocks = "".join(package_block(p) for p in packages) or "<p>No packages yet. The templates below show what each one holds.</p>"
    templates = "".join(template_block(k, ROOT / "templates" / k) for k in ("skill", "automation") if (ROOT / "templates" / k).exists())
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>ailoom_auto overview</title>
<style>
:root{{--bg:#fafaf8;--fg:#1d1d1b;--muted:#6b6b66;--line:#e2e1dc;--card:#fff;--accent:#3b6fd8;--ok:#1d9e75;--draft:#8a8a85}}
@media (prefers-color-scheme:dark){{:root{{--bg:#161615;--fg:#ecebe6;--muted:#9c9b95;--line:#2e2e2b;--card:#1f1f1d}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 system-ui,-apple-system,sans-serif}}
main{{max-width:1000px;margin:0 auto;padding:16px}}h1{{font-size:22px;margin:8px 0}}h2{{font-size:17px;margin:24px 0 8px}}
.meta{{color:var(--muted);font-size:13px}}section{{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:16px;margin:12px 0;overflow-x:auto}}
details{{border:1px solid var(--line);border-radius:8px;margin:8px 0;background:var(--card)}}summary{{cursor:pointer;padding:10px 12px}}
.body{{padding:0 12px 12px}}table{{border-collapse:collapse;font-size:13px;margin:8px 0}}th,td{{border:1px solid var(--line);padding:4px 8px;text-align:left;vertical-align:top}}
.tag{{font-size:12px;border-radius:999px;padding:1px 8px;margin-left:6px;border:1px solid var(--line);color:var(--muted)}}.tag.released{{color:var(--ok);border-color:var(--ok)}}
.files{{font-family:ui-monospace,monospace;font-size:12px;color:var(--muted)}}a{{color:var(--accent)}}
</style></head><body><main>
<h1>ailoom_auto</h1>
<p class="meta">Version {esc(version)} · {len(packages)} packages · {released} released · generated by scripts/build_site.py</p>
<p>Free, open automations for everyday work: AI agent skills and small scripts. Each package does one job and ships with a synthetic example and tests.</p>
<h2>How a package moves</h2>
<section><pre class="mermaid">{FLOW}</pre></section>
<h2>What is here</h2>
<section><pre class="mermaid">{catalog_graph(packages)}</pre></section>
<h2>Packages</h2>
{blocks}
<h2>Templates</h2>
{templates}
<p class="meta">Source: catalog.json, the package folders, and graph/*.json of graph automations. Rules: AGENTS.md.</p>
</main>
<script src="{MERMAID}"></script>
<script>if (window.mermaid) mermaid.initialize({{startOnLoad: true, theme: matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'default'}});</script>
</body></html>
"""


def main():
    page = build()
    if "--check" in sys.argv:
        if not OUT.exists() or OUT.read_text() != page:
            print("docs/index.html is stale: run python3 scripts/build_site.py")
            return 1
        print("site ok")
        return 0
    OUT.write_text(page)
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
