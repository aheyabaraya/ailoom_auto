#!/usr/bin/env python3
"""Build the generated pages in docs/: one page per package, and an index that links them.

Usage: python3 scripts/build_site.py [--check]

docs/index.html: how a package moves, the package map, and a link per package.
docs/packages/<domain>/<name>.html: one package's summary, inputs and outputs, graph (for graph automations,
one toggle per node with its model context and schema), dependencies and licenses, files, changelog, and its
manifest row. Pages hold no dates or random values, so --check compares them byte for byte and fails when one
is stale or when a page has no package.
"""
import html
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
MERMAID = "https://cdn.jsdelivr.net/npm/mermaid@11.4.1/dist/mermaid.min.js"
KINDS = {"skill": "skills", "automation": "automations"}

FLOW = """flowchart LR
  I([Idea]) --> P[Package: skill or automation]
  P --> C{check, manifest, tests pass?}
  C -- no --> P
  C -- yes --> V[Version raised, changelog written]
  V --> S[Pages rebuilt]
  V --> T[Tag v-VERSION]
  V --> X([Post on X and Threads])"""

STYLE = """:root{--bg:#fafaf8;--fg:#1d1d1b;--muted:#6b6b66;--line:#e2e1dc;--card:#fff;--accent:#3b6fd8;--ok:#1d9e75}
@media (prefers-color-scheme:dark){:root{--bg:#161615;--fg:#ecebe6;--muted:#9c9b95;--line:#2e2e2b;--card:#1f1f1d}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 system-ui,-apple-system,sans-serif}
main{max-width:1000px;margin:0 auto;padding:16px}h1{font-size:22px;margin:8px 0}h2{font-size:17px;margin:24px 0 8px}
.meta{color:var(--muted);font-size:13px}section{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:16px;margin:12px 0;overflow-x:auto}
details{border:1px solid var(--line);border-radius:8px;margin:8px 0;background:var(--card)}summary{cursor:pointer;padding:10px 12px}
.body{padding:0 12px 12px}table{border-collapse:collapse;font-size:13px;margin:8px 0}th,td{border:1px solid var(--line);padding:4px 8px;text-align:left;vertical-align:top}
.tag{font-size:12px;border-radius:999px;padding:1px 8px;margin-left:6px;border:1px solid var(--line);color:var(--muted)}.tag.released{color:var(--ok);border-color:var(--ok)}
.files,pre.log{font-family:ui-monospace,monospace;font-size:12px;color:var(--muted);white-space:pre-wrap}a{color:var(--accent)}
.card{display:block;border:1px solid var(--line);border-radius:8px;padding:10px 12px;margin:8px 0;background:var(--card);text-decoration:none;color:var(--fg)}"""


def esc(v):
    return html.escape(str(v if v is not None else ""))


def nid(text):
    return re.sub(r"[^A-Za-z0-9_]", "_", text)


def shell(title, body, home=""):
    back = f'<p class="meta"><a href="{home}index.html">All packages</a></p>' if home else ""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title><style>{STYLE}</style></head><body><main>{back}{body}</main>
<script src="{MERMAID}"></script>
<script>if (window.mermaid) mermaid.initialize({{startOnLoad: true, theme: matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'default'}});</script>
</body></html>
"""


def toggle(title, body, badge="", open_=False):
    return f'<details{" open" if open_ else ""}><summary><b>{esc(title)}</b> {badge}</summary><div class="body">{body}</div></details>'


def summary(folder, kind):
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


def manifest_rows():
    p = ROOT / "manifest.csv"
    if not p.exists():
        return {}
    lines = p.read_text().splitlines()
    head = lines[0].split(",")
    return {r[0]: dict(zip(head, r)) for r in (l.split(",") for l in lines[1:]) if r}


def graph_section(folder):
    g = folder / "graph"
    if not (g / "nodes.json").exists():
        return ""
    nodes = json.loads((g / "nodes.json").read_text()).get("nodes", [])
    edges = json.loads((g / "edges.json").read_text()).get("edges", []) if (g / "edges.json").exists() else []
    order = json.loads((g / "graph.json").read_text()).get("order", []) if (g / "graph.json").exists() else []
    lines = ["flowchart LR"]
    for n in nodes:
        label = esc(n["node_id"])
        lines.append(f"  {nid(n['node_id'])}" + ("{" + label + "}" if n.get("kind") == "judgment" else f"[{label}]"))
    lines += [f"  {nid(a)} --> {nid(b)}" for a, b in zip(order, order[1:])]
    lines += [f"  {nid(e['from'])} -- {esc(e.get('verdict', ''))} --> {nid(e['to'])}" for e in edges]
    per_node = "".join(toggle(
        n["node_id"],
        f"<table><tr><th>Kind</th><td>{esc(n.get('kind', 'step'))}</td></tr><tr><th>Calls a model</th><td>{esc(n.get('model', False))}</td></tr>"
        f"<tr><th>Model context</th><td>{esc(', '.join(n.get('context', [])) or 'none')}</td></tr><tr><th>Output schema</th><td>{esc(n.get('schema', ''))}</td></tr></table>",
        f'<span class="tag">{esc(n.get("kind", "step"))}</span>') for n in nodes)
    return toggle("Graph", f'<pre class="mermaid">{chr(10).join(lines)}</pre><p class="meta">One toggle per node:</p>{per_node}', open_=True)


def package_page(pkg, manifest):
    kind = pkg["kind"]
    folder = ROOT / KINDS[kind] / pkg["id"]
    rows = [("Kind", kind), ("Domain", pkg["id"].split("/")[0]), ("Status", pkg.get("status")), ("Version", pkg.get("version")),
            ("Released", pkg.get("released") or "not yet"), ("Runs on", ", ".join(pkg.get("hosts", [])))]
    io_rows = [("Inputs", ", ".join(pkg.get("inputs", []))), ("Outputs", ", ".join(pkg.get("outputs", [])))]
    deps = pkg.get("dependencies", [])
    parts = [
        f"<h1>{esc(pkg.get('title') or pkg['id'])}</h1><p>{esc(summary(folder, kind))}</p>",
        toggle("About", "<table>" + "".join(f"<tr><th>{esc(k)}</th><td>{esc(v)}</td></tr>" for k, v in rows if v) + "</table>", open_=True),
        toggle("Inputs and outputs", "<table>" + "".join(f"<tr><th>{esc(k)}</th><td>{esc(v) or 'not stated'}</td></tr>" for k, v in io_rows) + "</table>"),
        graph_section(folder),
        toggle("Dependencies and licenses", ("<ul>" + "".join(f"<li>{esc(d['name'])} {esc(d['version'])}: {esc(d['license'])}</li>" for d in deps) + "</ul>") if deps else "<p>Standard library only.</p>"),
        toggle("Files", "<ul class=\"files\">" + "".join(f"<li>{esc(f)}</li>" for f in files_of(folder)) + "</ul>"),
    ]
    log = folder / "CHANGELOG.md"
    if log.exists():
        parts.append(toggle("Changelog", f'<pre class="log">{esc(log.read_text())}</pre>'))
    m = manifest.get(pkg["id"])
    if m:
        parts.append(toggle("Manifest", f"<table><tr><th>Version</th><td>{esc(m['version'])}</td></tr><tr><th>Files hashed</th><td>{esc(m['files'])}</td></tr><tr><th>Content hash</th><td class=\"files\">{esc(m['content_hash'])}</td></tr></table>"))
    if pkg.get("posts"):
        parts.append(toggle("Posts", "<ul>" + "".join(f'<li><a href="{esc(u)}">{esc(u)}</a></li>' for u in pkg["posts"]) + "</ul>"))
    return shell(f"{pkg['id']} · ailoom_auto", "".join(parts), home="../../")


def index_page(packages):
    version = (ROOT / "VERSION").read_text().strip()
    released = sum(1 for p in packages if p.get("status") == "released")
    domains = sorted({p["id"].split("/")[0] for p in packages} | {d.name for d in (ROOT / "skills").iterdir() if d.is_dir()})
    graph = ["flowchart LR", "  R([ailoom_auto])"] + [f"  R --> D_{nid(d)}[{esc(d)}]" for d in domains]
    graph += [f"  D_{nid(p['id'].split('/')[0])} --> P_{nid(p['id'])}([{esc(p['id'].split('/')[1])} {esc(p['version'])}])" for p in packages]
    cards = "".join(
        f'<a class="card" href="packages/{esc(p["id"])}.html"><b>{esc(p.get("title") or p["id"])}</b>'
        f'<span class="tag {esc(p.get("status"))}">{esc(p.get("status"))} {esc(p.get("version"))}</span><br>'
        f'<span class="meta">{esc(p["id"])} · {esc(p["kind"])}</span></a>' for p in packages) or "<p>No packages yet.</p>"
    templates = "".join(toggle(f"Template: {k}", "<ul class=\"files\">" + "".join(f"<li>{esc(f)}</li>" for f in files_of(ROOT / "templates" / k)) + "</ul>")
                        for k in ("skill", "automation") if (ROOT / "templates" / k).exists())
    body = (f"<h1>ailoom_auto</h1><p class=\"meta\">Version {esc(version)} · {len(packages)} packages · {released} released · generated by scripts/build_site.py</p>"
            "<p>Free, open automations for everyday work: AI agent skills and small scripts. Each package has its own page.</p>"
            f"<h2>How a package moves</h2><section><pre class=\"mermaid\">{FLOW}</pre></section>"
            f"<h2>What is here</h2><section><pre class=\"mermaid\">{chr(10).join(graph)}</pre></section>"
            f"<h2>Packages</h2>{cards}<h2>Templates</h2>{templates}")
    return shell("ailoom_auto", body)


def build():
    packages = sorted(json.loads((ROOT / "catalog.json").read_text())["packages"], key=lambda p: p["id"])
    manifest = manifest_rows()
    pages = {"index.html": index_page(packages)}
    for p in packages:
        pages[f"packages/{p['id']}.html"] = package_page(p, manifest)
    return pages


def main():
    pages = build()
    on_disk = {str(p.relative_to(DOCS)) for p in DOCS.rglob("*.html")}
    if "--check" in sys.argv:
        stale = [rel for rel, text in pages.items() if not (DOCS / rel).exists() or (DOCS / rel).read_text() != text]
        extra = sorted(on_disk - set(pages))
        if stale or extra:
            print("pages are stale: run python3 scripts/build_site.py\n  " + "\n  ".join(stale + [f"{e} (no package)" for e in extra]))
            return 1
        print(f"site ok ({len(pages)} pages)")
        return 0
    for rel in on_disk - set(pages):
        (DOCS / rel).unlink()
    for rel, text in pages.items():
        (DOCS / rel).parent.mkdir(parents=True, exist_ok=True)
        (DOCS / rel).write_text(text)
    print(f"wrote {len(pages)} pages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
