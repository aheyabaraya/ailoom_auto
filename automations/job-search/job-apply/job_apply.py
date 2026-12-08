#!/usr/bin/env python3
"""job-apply: collect Korean job postings, re-read each posting body, score it, build an apply queue, gate attachments, record results.

One command per node. Each node reads and writes files under <data>/runs/<date>/, so an agent only runs commands.

  python3 job_apply.py run --config config.json            # collect -> dedupe -> review -> score -> queue -> checklist
  python3 job_apply.py <node> --config config.json [--help] # collect dedupe review score queue checklist attach-check record

Sites: wanted, jobkorea, saramin, linkareer. Sites that answer 403 or a Cloudflare challenge are skipped, never bypassed.
Submitting an application is never done by this script. A person approves each submit in the browser.
"""
import argparse
import csv
import datetime as dt
import html
import io
import json
import math
import pathlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
QUEUE_COLS = ["track", "class", "criteria", "fit", "company", "title", "size", "location", "pay", "deadline", "url", "check", "route", "route_why", "career", "employment", "site", "id", "portfolio"]
APPLIED_COLS = ["date", "company", "title", "site", "result", "reason", "url"]
KST = dt.timezone(dt.timedelta(hours=9))
CLASSES = ["strategic", "stretch", "broad", "spare"]


class RateLimited(Exception):
    pass


# ---------- files ----------
def today():
    return dt.datetime.now(KST).strftime("%Y-%m-%d")


def read_jsonl(p):
    p = pathlib.Path(p)
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    return out


def write_jsonl(p, rows):
    pathlib.Path(p).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def read_jobs(p):
    p = pathlib.Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"about": "", "jobs": []}


def write_jobs(p, data):
    # One job per line, so a diff shows one changed posting as one changed line.
    body = ",\n".join("    " + json.dumps(j, ensure_ascii=False) for j in data["jobs"])
    pathlib.Path(p).write_text('{\n  "about": ' + json.dumps(data.get("about", ""), ensure_ascii=False) + ',\n  "jobs": [\n' + body + "\n  ]\n}\n", encoding="utf-8")


def read_csv(p):
    p = pathlib.Path(p)
    if not p.exists():
        return []
    return list(csv.DictReader(io.StringIO(p.read_text(encoding="utf-8-sig"))))


def write_csv(p, rows, cols):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)
    pathlib.Path(p).write_text("\ufeff" + buf.getvalue(), encoding="utf-8")


def append_csv(p, cols, row):
    p = pathlib.Path(p)
    new = not p.exists()
    with p.open("a", encoding="utf-8", newline="") as f:
        if new:
            f.write("\ufeff")
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        if new:
            w.writeheader()
        w.writerow(row)


# ---------- text ----------
def html_text(h):
    h = re.sub(r"<(script|style|noscript)[^>]*>.*?</\1>", " ", str(h or ""), flags=re.S | re.I)
    h = re.sub(r"<br\s*/?>|</(p|div|li|tr|h\d|dt|dd|td|th)>", "\n", h, flags=re.I)
    h = html.unescape(re.sub(r"<[^>]+>", " ", h))
    h = re.sub(r"[ \t\u00a0\u200b]+", " ", h)
    return re.sub(r"\n\s*\n+", "\n", h).strip()


def norm(s):
    return re.sub(r"\(.*?\)|\[.*?\]|\u321c|\uc8fc\uc2dd\ud68c\uc0ac|\ucc44\uc6a9|\ubaa8\uc9d1|\uc2e0\uc785|\uacbd\ub825|\s|[\u00b7/,.\-_|~!]", "", str(s or "")).lower()


def similar(a, b):
    ga = {norm(a)[i:i + 2] for i in range(len(norm(a)) - 1)}
    gb = {norm(b)[i:i + 2] for i in range(len(norm(b)) - 1)}
    if not ga or not gb:
        return 1.0 if norm(a) == norm(b) else 0.0
    return len(ga & gb) / min(len(ga), len(gb))


def rx(pattern):
    return re.compile(pattern, re.I) if pattern else None


def posting_id(url):
    u = url or ""
    for site, pat in (("wanted", r"wanted\.co\.kr/wd/(\d+)"), ("jobkorea", r"GI_Read/(\d+)"), ("saramin", r"saramin\.co\.kr/.*rec_idx=(\d+)"), ("linkareer", r"linkareer\.com/activity/(\d+)")):
        m = re.search(pat, u)
        if m:
            return site, m.group(1)
    return "other", u


def apply_url(url):
    site, pid = posting_id(url)
    # The JobKorea quick-apply button opens a popup that embedded browsers block; this page is the same form.
    return f"https://www.jobkorea.co.kr/Recruit/OnPass?gNo={pid}&pass_chk=1&Pass_Match=1" if site == "jobkorea" else url


# ---------- http ----------
class Http:
    def __init__(self, cfg):
        self.wait = cfg.get("http", {}).get("rate_limit_wait_ms", 180000) / 1000

    def get(self, url, json_out=False, referer=None, body=None):
        headers = {"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9", "Accept": "application/json" if json_out else "text/html,*/*"}
        if referer:
            headers["Referer"] = referer
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
            if referer:
                headers["Origin"] = "{0.scheme}://{0.netloc}".format(urllib.parse.urlparse(referer))
        for attempt in range(2):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers), timeout=30) as r:
                    text = r.read().decode("utf-8", "ignore")
                    return json.loads(text) if json_out else text
            except urllib.error.HTTPError as e:
                if e.code in (403, 429):
                    if attempt == 0:
                        print(f"  rate limited ({e.code}); waiting {int(self.wait)} s")
                        time.sleep(self.wait)
                        continue
                    raise RateLimited(url)
                if e.code == 404:
                    return None
                raise
        return None


# ---------- collect ----------
def categorize(title, cfg):
    """Title -> track. The first matching rule wins; an exclude rule drops the posting."""
    for r in cfg["roles"]["rules"]:
        if not rx(r["match"]).search(title or ""):
            continue
        if r.get("also") and not rx(r["also"]).search(title):
            continue
        if r.get("unless") and rx(r["unless"]).search(title):
            continue
        return (None, r["exclude"]) if r.get("exclude") else (r["track"], "")
    return None, "out of scope"


def parse_saramin_search(page):
    """Saramin search HTML -> cards. exp_cd=1 returns new-grad and no-experience-required postings."""
    out = []
    for part in str(page).split('<div class="item_recruit" value="')[1:]:
        rid = re.match(r"(\d+)", part)
        title = re.search(r'class="job_tit">\s*<a[^>]*title="([^"]*)"', part)
        company = re.search(r'class="corp_name">\s*<a[^>]*>([^<]*)<', part)
        csn = re.search(r'company-info/view\?csn=([^"&]+)', part)
        cond = re.search(r'class="job_condition">(.*?)</div>', part, re.S)
        spans = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s)).strip() for s in re.findall(r"<span>(.*?)</span>", cond.group(1) if cond else "", re.S)]
        if rid and title:
            out.append({"site": "saramin", "url": f"https://www.saramin.co.kr/zf_user/jobs/relay/view?rec_idx={rid.group(1)}",
                        "company": html.unescape(company.group(1)).strip() if company else "", "title": re.sub(r"\s*\(D-\d+\)\s*$", "", html.unescape(title.group(1))),
                        "location": spans[0] if spans else "", "career_card": spans[1] if len(spans) > 1 else "", "csn": csn.group(1) if csn else ""})
    return out


def linkareer_card(a):
    close = ""
    if a.get("recruitCloseAt"):
        close = dt.datetime.fromtimestamp(int(a["recruitCloseAt"]) / 1000, KST).strftime("%Y-%m-%d")
    return {"site": "linkareer", "url": f"https://linkareer.com/activity/{a['id']}", "company": a.get("organizationName", ""), "title": a.get("title", ""),
            "location": ", ".join(r["name"] for r in a.get("regions") or []), "deadline": close or "rolling", "job_types": a.get("jobTypes") or []}


LK_SEARCH = 'query($q:String,$page:Int!){activities(filterBy:{q:$q,activityTypeID:"5",status:OPEN},pagination:{page:$page,pageSize:40}){nodes{id title organizationName recruitCloseAt jobTypes regions{name}}}}'
LK_ONE = "query($id:ID!){activity(id:$id){id title organizationName organizationType status recruitCloseAt jobTypes applyDetail applyTypes{name} addresses{address} regions{name} detailText{text}}}"


def node_collect(ctx):
    cfg, run = ctx["cfg"], ctx["run"]
    http = Http(cfg)
    cand_p, prog_p = run / "candidates.jsonl", run / "collect-progress.json"
    prog = json.loads(prog_p.read_text()) if prog_p.exists() else {"done": [], "excluded": [], "problems": []}
    have = {c["url"] for c in read_jsonl(cand_p)}
    area_out = rx(cfg["locations"].get("collect_exclude"))
    added = 0

    def add(c, via):
        nonlocal added
        track, why = categorize(c["title"], cfg)
        if c["url"] in have:
            return
        if not track or (area_out and area_out.search(c.get("location", ""))):
            prog["excluded"] = (prog["excluded"] + [f"{c['company']} / {c['title']} ({why or 'area'})"])[-600:]
            return
        have.add(c["url"])
        with cand_p.open("a", encoding="utf-8") as f:
            f.write(json.dumps({**c, "track": track, "via": via, "collected": ctx["date"]}, ensure_ascii=False) + "\n")
        added += 1

    def done(key):
        prog["done"].append(key)
        prog_p.write_text(json.dumps(prog, ensure_ascii=False))

    for site in cfg.get("sites_order", []):
        s = dict(cfg["sites"].get(site) or {})
        if not s.get("enabled", True):
            continue
        if ctx["quick"]:
            s["queries"], s["search_pages"] = s.get("queries", [])[:2], 1
            s["list_tags"] = dict(list(s.get("list_tags", {}).items())[:1])
        try:
            for q in s.get("queries", []):
                key = f"{site}:{q}"
                if key in prog["done"]:
                    continue
                for page in range(1, s.get("search_pages", 2) + 1):
                    n = 0
                    if site == "wanted":
                        qs = urllib.parse.urlencode([("query", q), ("country", "kr"), ("years", "0"), ("years", "2"), ("limit", "20"), ("offset", str((page - 1) * 20))])
                        d = http.get(f"https://www.wanted.co.kr/api/chaos/search/v1/position?{qs}", json_out=True, referer="https://www.wanted.co.kr/search") or {}
                        for p in d.get("data") or []:
                            n += 1
                            add({"site": "wanted", "url": f"https://www.wanted.co.kr/wd/{p['id']}", "company": (p.get("company") or {}).get("name", ""), "title": p.get("position", ""),
                                 "location": " ".join(x for x in ((p.get("address") or {}).get("location", ""), (p.get("address") or {}).get("district", "")) if x)}, f"wanted search {q}")
                    elif site == "jobkorea":
                        for ct in s.get("career_types", ["1", "4"]):
                            h = http.get(f"https://www.jobkorea.co.kr/Search/?{urllib.parse.urlencode({'stext': q, 'careerType': ct, 'Page_No': page})}") or ""
                            u = h.replace('\\"', '"')
                            for m in re.finditer(r'\{"id":"(\d+)","legacyJobNo".*?"title":"([^"]*)".*?"(?:postingCompanyName|companyName)":"([^"]*)"', u):
                                n += 1
                                add({"site": "jobkorea", "url": f"https://www.jobkorea.co.kr/Recruit/GI_Read/{m.group(1)}", "company": m.group(3), "title": m.group(2), "location": ""}, f"jobkorea search {q}")
                    elif site == "saramin":
                        h = http.get(f"https://www.saramin.co.kr/zf_user/search/recruit?{urllib.parse.urlencode({'searchword': q, 'exp_cd': s.get('exp_cd', '1'), 'recruitPage': page, 'recruitPageCount': 40})}") or ""
                        card_out = rx(s.get("card_career_exclude"))
                        for c in parse_saramin_search(h):
                            n += 1
                            if card_out and card_out.search(c["career_card"]) and not re.search("\uc2e0\uc785|\ubb34\uad00", c["career_card"]):
                                continue
                            add(c, f"saramin search {q}")
                    elif site == "linkareer":
                        d = http.get("https://api.linkareer.com/graphql", json_out=True, referer="https://linkareer.com/", body={"query": LK_SEARCH, "variables": {"q": q, "page": page}}) or {}
                        for a in ((d.get("data") or {}).get("activities") or {}).get("nodes") or []:
                            n += 1
                            c = linkareer_card(a)
                            if c["job_types"] and all(t == "EXPERIENCED" for t in c["job_types"]):
                                continue
                            add(c, f"linkareer search {q}")
                    else:
                        print(f"{site}: not supported; skipped")
                        break
                    time.sleep(s.get("delay_ms", 1000) / 1000)
                    if n < 20:
                        break
                done(key)
        except (RateLimited, urllib.error.URLError) as e:
            # One blocked site does not stop the others. A rerun skips finished queries.
            prog["problems"] = (prog["problems"] + [f"{ctx['date']} {site}: {e}"])[-20:]
            prog_p.write_text(json.dumps(prog, ensure_ascii=False))
            print(f"{site}: stopped ({e})")
    print(f"collect: {added} new candidates, {len(have)} in today's folder")


# ---------- dedupe ----------
def same_job(a, b, cfg):
    ca, cb = norm(a.get("company")), norm(b.get("company"))
    if not ca or not cb or (ca != cb and ca not in cb and cb not in ca and similar(a["company"], b["company"]) < 0.8):
        return False
    return norm(a.get("title")) == norm(b.get("title")) or similar(a.get("title"), b.get("title")) >= cfg.get("dedupe", {}).get("title_similarity", 0.7)


def site_rank(cfg, site):
    order = cfg.get("sites_order", [])
    return order.index(site) if site in order else 99


def node_dedupe(ctx):
    cfg, run = ctx["cfg"], ctx["run"]
    cands = sorted(read_jsonl(run / "candidates.jsonl"), key=lambda c: site_rank(cfg, c["site"]))
    jobs = read_jobs(ctx["jobs"])["jobs"]
    urls = {j.get("url") for j in jobs}
    keep, dropped = [], 0
    for c in cands:
        if c["url"] in urls or any(same_job(c, j, cfg) for j in jobs):
            dropped += 1
            continue
        twin = next((k for k in keep if same_job(c, k, cfg)), None)
        if twin:  # the same posting on two sites: keep the earlier site in sites_order
            twin.setdefault("also", []).append(c["url"])
            dropped += 1
            continue
        keep.append(c)
    write_jsonl(run / "new.jsonl", keep)
    print(f"dedupe: {len(cands)} candidates -> {len(keep)} new ({dropped} known or duplicate)")


# ---------- review ----------
H_DUTY = re.compile(r"\uc8fc\uc694\s*\uc5c5\ubb34|\ub2f4\ub2f9\s*\uc5c5\ubb34|\uc5c5\ubb34\s*\ub0b4\uc6a9|\ud558\ub294\s*\uc77c|Responsibilit|Role", re.I)
H_PREF = re.compile(r"\uc6b0\ub300|Preferred|Nice to", re.I)
H_REQ = re.compile(r"\uc790\uaca9\s*\uc694\uac74|\uc9c0\uc6d0\s*\uc790\uaca9|\ud544\uc218|Requirement|Qualification", re.I)
H_PROC = re.compile(r"\uc804\ud615|\ucc44\uc6a9\s*\uc808\ucc28|Process|Hiring", re.I)
H_STOP = re.compile(r"\ubcf5\ub9ac|\ud61c\ud0dd|\uadfc\ubb34\s*(\uc870\uac74|\ud658\uacbd|\ud615\ud0dc|\uc2dc\uac04)|\uae30\ud0c0|\uc720\uc758|\uc81c\ucd9c\s*\uc11c\ub958|\ud68c\uc0ac\s*\uc18c\uac1c|About", re.I)


def sections(text):
    """Split a posting body into duties, required, preferred, and process lines by their short headings."""
    out, cur = {"duties": [], "required": [], "preferred": [], "process": []}, None
    heads = (("preferred", H_PREF), ("process", H_PROC), ("duties", H_DUTY), ("required", H_REQ))
    for raw in str(text).split("\n"):
        line = raw.strip()
        if not line:
            continue
        if len(line) <= 32:
            hit = next((k for k, pat in heads if pat.search(line)), None)
            if hit:
                cur = hit
                continue
            if H_STOP.search(line):
                cur = None
                continue
        if not cur:
            continue
        item = re.sub(r"^[\s\-\u2013\u2022\u00b7*\u25b6\u25a0\u25a1\u25c6\u2714\u2713\u318d]+|^\d+[.)]\s*", "", line).strip()
        if len(item) >= 4 and len(out[cur]) < 8:
            out[cur].append(item[:90])
    return out


def body_career(text, cfg):
    """Experience is read from the body, not the card. A card can say 'no experience required' while the body asks for ten years."""
    max_min = cfg.get("career", {}).get("max_min_years", 0)
    if re.search(r"\uc2e0\uc785\s*(\uc9c0\uc6d0\s*)?(\ubd88\uac00|\uc81c\uc678)", text):
        return "body: new graduates not accepted"
    senior = rx(cfg.get("career", {}).get("senior_body"))
    for line in str(text).split("\n"):
        if re.search(r"\uc6b0\ub300|preferred|plus", line, re.I):
            continue
        if senior and senior.search(line):
            return f"body: {line.strip()[:40]}"
        m = re.search(r"(?:\uacbd\ub825|\uc2e4\ubb34|\uad00\ub828 ?\uc5c5\ubb34|\uc5c5\ubb34 ?\uacbd\ud5d8|IT|PM|\uae30\ud68d|\uac1c\ubc1c)[^.\n]{0,15}?(\d+)\s*\ub144\s*(?:\uc774\uc0c1|\u2191)", line)
        if m and int(m.group(1)) > max_min and not re.search("\uc2e0\uc785|\ubb34\uad00", line):
            return f"body: {m.group(0)[:40]}"
    return ""


def track_from_body(o, text, cfg):
    """The build portfolio fits only when the main duties are building automation, agents, or internal AI tools.
    AI used as a tool inside a planning, PM, business, or sales role goes to the service track, and so does a posting that requires a planning portfolio."""
    T = cfg.get("tracks_by_body")
    if not T:
        return {}
    build, svc_pf, ax = rx(T["build_duties"]), rx(T.get("service_portfolio")), rx(T.get("ax_body"))
    plan, plan_unless = rx(T.get("planning_title")), rx(T.get("planning_title_unless"))
    planning = bool(plan and plan.search(o["title"]) and not (plan_unless and plan_unless.search(o["title"])))
    lines = o.get("duties") or str(text).split("\n")
    builds = sum(1 for line in lines if build.search(line))
    if svc_pf and svc_pf.search(text):
        return {"track": T["service_track"], "portfolio": "service", "track_why": "planning portfolio required"}
    if builds >= (T.get("min_build_lines_planning_title", 2) if planning else T.get("min_build_lines", 1)):
        return {"track": T["ax_track"], "portfolio": "build", "track_why": f"{builds} build lines in duties"}
    move = {"track": T["service_track"]} if o.get("track") in T.get("ax_like_tracks", [T["ax_track"]]) else {}
    why = "AI is a tool in this role, not the work" if ax and ax.search(text) else "no build duties in the body"
    return {**move, "portfolio": "service", "track_why": why}


def tier_of(sales, employees, org_type, cfg):
    t = cfg.get("company_tiers", {})
    rank = {"large": 4, "mid": 3, "small": 2, "micro": 1, "": 0}
    by_type = "large" if re.search("\ub300\uae30\uc5c5|\uacf5\uae30\uc5c5|\uacf5\uacf5", org_type or "") else "mid" if re.search("\uc911\uacac", org_type or "") else ""
    by_sales = "large" if sales >= t.get("large_sales_won", 1e12) else "mid" if sales >= t.get("mid_sales_won", 1e11) else "small" if sales >= t.get("small_sales_won", 1e10) else "micro" if sales else ""
    by_emp = "mid" if employees >= t.get("mid_employees", 300) else "small" if employees >= t.get("small_employees", 50) else "micro" if employees else ""
    best = max((by_type, by_sales, by_emp), key=lambda x: rank[x])
    return best or ("small" if re.search("\uc911\uc18c", org_type or "") else "unknown")


def won(s):
    m = re.search(r"(?:(\d+)\s*\uc870)?\s*(?:([\d,]+)\s*\uc5b5)?\s*(?:([\d,]+)\s*\ub9cc)?", s or "")
    if not m or not any(m.groups()):
        return 0
    n = lambda x: int(str(x or 0).replace(",", ""))
    return n(m.group(1)) * 10**12 + n(m.group(2)) * 10**8 + n(m.group(3)) * 10**4


def read_posting(http, site, pid, c, cfg):
    """Fetch the real posting. Returns a dict with status, deadline, body text, images, apply route signals, company size."""
    if site == "wanted":
        d = (http.get(f"https://www.wanted.co.kr/api/v4/jobs/{pid}", json_out=True, referer=f"https://www.wanted.co.kr/wd/{pid}") or {}).get("job")
        if not d:
            return {"missing": True}
        det = d.get("detail") or {}
        comp = http.get(f"https://www.wanted.co.kr/company/{(d.get('company') or {}).get('id')}") or ""
        sales = re.search(r'"totalSales":(\d+)', comp.replace('\\"', '"'))
        emp = re.search(r'"npsEmployeeCount":(\d+)', comp.replace('\\"', '"'))
        return {"status": "open" if d.get("status") == "active" else "closed", "deadline": (d.get("due_time") or "")[:10], "company": (d.get("company") or {}).get("name", ""),
                "title": d.get("position", ""), "location": ((d.get("address") or {}).get("full_location") or ""), "min_years": d.get("annual_from") or 0,
                "text": "\n".join(det.get(k) or "" for k in ("intro", "main_tasks", "requirements", "preferred_points", "hire_rounds")),
                "duties": det.get("main_tasks", ""), "required": det.get("requirements", ""), "preferred": det.get("preferred_points", ""), "process": det.get("hire_rounds", ""),
                "route": "platform", "route_why": "wanted apply" if not d.get("out_link") else "", "out_link": d.get("out_link") or "", "images": [],
                "tier": tier_of(int(sales.group(1)) if sales else 0, int(emp.group(1)) if emp else 0, "", cfg)}
    if site == "jobkorea":
        page = http.get(f"https://www.jobkorea.co.kr/Recruit/GI_Read/{pid}") or ""
        if not page:
            return {"missing": True}
        body = http.get(f"https://www.jobkorea.co.kr/Recruit/GI_Read_Comt_Ifrm?Gno={pid}", referer=f"https://www.jobkorea.co.kr/Recruit/GI_Read/{pid}") or ""
        text = html_text(page)
        end = re.search(r'"applicationEndAt":"(\d{4}-\d{2}-\d{2})', page.replace('\\"', '"'))
        closed = bool(re.search("\ub9c8\uac10\ub418\uc5c8\uc2b5\ub2c8\ub2e4|\ub9c8\uac10\ub41c \uacf5\uace0|\ub9c8\uac10\uacf5\uace0|\uc811\uc218\uac00 \ub9c8\uac10", text)) or not re.search(r"\uc989\uc2dc\s*\uc9c0\uc6d0|\ud648\ud398\uc774\uc9c0\s*\uc9c0\uc6d0", text)
        return {"status": "closed" if closed else "open", "deadline": end.group(1) if end else "", "text": html_text(body), "images": re.findall(r'<img[^>]+src="([^"]+)"', body),
                "route": "platform" if re.search(r"\uc989\uc2dc\s*\uc9c0\uc6d0", text) else "homepage", "route_why": "jobkorea quick apply" if re.search(r"\uc989\uc2dc\s*\uc9c0\uc6d0", text) else "jobkorea homepage apply",
                "tier": tier_of(0, int((re.search(r'"employeeCount":(\d+)', page.replace('\\"', '"')) or [0, 0])[1]), (re.search(r'"companyTypeName":"([^"]*)"', page.replace('\\"', '"')) or [0, ""])[1], cfg)}
    if site == "saramin":
        page = http.get(f"https://www.saramin.co.kr/zf_user/jobs/relay/view?rec_idx={pid}") or ""
        if not page:
            return {"missing": True}
        body = http.get(f"https://www.saramin.co.kr/zf_user/jobs/relay/view-detail?rec_idx={pid}&rec_seq=0", referer="https://www.saramin.co.kr/") or ""
        og = html.unescape((re.search(r'<meta property="og:description" content="([^"]*)"', page) or [None, ""])[1])
        end = re.search(r"\ub9c8\uac10\uc77c:(\d{4}-\d{2}-\d{2})", og)
        info = {}
        if c.get("csn"):
            t = html_text(http.get(f"https://www.saramin.co.kr/zf_user/company-info/view?csn={c['csn']}") or "")
            t = re.sub(r"\s*\n\s*", "\n", t)
            emp = re.search(r"([\d,]+)\s*\uba85\n\uc0ac\uc6d0\uc218", t)
            info = {"org_type": (re.search(r"\uae30\uc5c5\ud615\ud0dc:\s*([^,\n]+)", t) or [None, ""])[1], "employees": int(emp.group(1).replace(",", "")) if emp else 0, "sales": won((re.search(r"([^\n]*\uc6d0)\n\ub9e4\ucd9c\uc561", t) or [None, ""])[1])}
        platform = "sri_btn_immediately" in page
        return {"status": "closed" if re.search("\ub9c8\uac10\ub41c \uacf5\uace0|\uc9c0\uc6d0\uc774 \ub9c8\uac10|\uc811\uc218\uac00 \ub9c8\uac10", html_text(page)[:20000]) else "open", "deadline": end.group(1) if end else "", "text": html_text(body),
                "images": re.findall(r'<img[^>]+src="([^"]+)"', body), "route": "platform" if platform else "homepage", "route_why": "saramin apply" if platform else "saramin homepage apply",
                "tier": tier_of(info.get("sales", 0), info.get("employees", 0), info.get("org_type", ""), cfg) if info else "unknown"}
    if site == "linkareer":
        a = ((http.get("https://api.linkareer.com/graphql", json_out=True, referer="https://linkareer.com/", body={"query": LK_ONE, "variables": {"id": pid}}) or {}).get("data") or {}).get("activity")
        if not a:
            return {"missing": True}
        h = (a.get("detailText") or {}).get("text") or ""
        return {"status": "open" if a.get("status") == "OPEN" else "closed", "deadline": linkareer_card(a)["deadline"], "text": html_text(h), "images": re.findall(r'<img[^>]+src="([^"]+)"', h),
                "route": "homepage", "route_why": "linkareer: " + "/".join(x["name"] for x in a.get("applyTypes") or []), "tier": tier_of(0, 0, a.get("organizationType") or "", cfg),
                "location": ", ".join(x["address"] for x in a.get("addresses") or [] if x.get("address"))}
    return {"missing": True}


def km_from(location, cfg):
    """Straight-line km from config.locations.home to the first place name found in the location text, or None."""
    home = cfg["locations"].get("home")
    for name, lat, lng in cfg["locations"].get("places", []):
        if home and name in (location or ""):
            p = math.pi / 180
            h = math.sin((lat - home["lat"]) * p / 2) ** 2 + math.cos(home["lat"] * p) * math.cos(lat * p) * math.sin((lng - home["lng"]) * p / 2) ** 2
            return round(2 * 6371 * math.asin(math.sqrt(h)), 1)
    return None


def judge(c, r, cfg, day):
    """Gates, in order: status and deadline -> experience (body) -> location (with per-company overrides) -> track and portfolio (body) -> route -> size."""
    out = {**c, "reviewed": day}
    if r.get("missing"):
        return {**out, "verdict": "closed", "why": "posting removed"}
    for k in ("company", "title", "location"):
        out[k] = r.get(k) or c.get(k, "")
    if r.get("status") == "closed":
        return {**out, "verdict": "closed", "why": "closed on the site"}
    out["deadline"] = r.get("deadline") or c.get("deadline") or "rolling"
    if re.match(r"\d{4}-\d{2}-\d{2}", out["deadline"]) and out["deadline"] < day:
        return {**out, "verdict": "closed", "why": f"deadline {out['deadline']}"}
    text = r.get("text", "")
    max_min = cfg.get("career", {}).get("max_min_years", 0)
    if r.get("min_years", 0) > max_min:
        return {**out, "verdict": "drop", "why": f"needs {r['min_years']}+ years"}
    why = body_career(text, cfg)
    if why:
        return {**out, "verdict": "drop", "why": why}
    override = next((o for o in cfg["locations"].get("company_overrides", []) if o["company"] in out["company"]), None)
    block = rx(cfg["locations"].get("block"))
    if block and block.search(out["location"]) and not (override and override["action"] == "allow"):
        return {**out, "verdict": "drop", "why": f"location {out['location'][:30]}"}
    if override:
        out["override"] = override
    if r.get("duties") is not None:
        item = lambda t: [re.sub(r"^[\s\-\u2013\u2022\u00b7*\u318d]+", "", x).strip()[:90] for x in str(t).split("\n") if len(x.strip()) >= 4][:8]
        out.update(duties=item(r["duties"]), required=item(r["required"]), preferred=item(r["preferred"]), process=" > ".join(item(r["process"])))
    else:
        s = sections(text)
        out.update(duties=s["duties"], required=s["required"], preferred=s["preferred"], process=" > ".join(s["process"]))
    if len(text) < 200 and r.get("images"):
        out.update(image_only=True, image_urls=r["images"][:6])
    out.update(track_from_body(out, text, cfg))
    out.update(route=r.get("route", "check"), route_why=r.get("route_why", ""), tier=r.get("tier", "unknown"), text_head=re.sub(r"\s+", " ", text)[:1500])
    if r.get("out_link"):
        out.update(route="homepage", route_why="external apply link")
    return {**out, "verdict": "keep"}


def node_review(ctx):
    cfg, run = ctx["cfg"], ctx["run"]
    http = Http(cfg)
    cache_p = run / "review-cache.json"
    cache = json.loads(cache_p.read_text()) if cache_p.exists() else {}
    tracks = set(cfg.get("review", {}).get("tracks", []))
    targets = [c for c in read_jsonl(run / "new.jsonl") if not tracks or c.get("track") in tracks]
    targets.sort(key=lambda c: site_rank(cfg, c["site"]))
    targets = targets[: ctx["limit"]]
    print(f"review: opening {len(targets)} postings")
    out = []
    for c in targets:
        site, pid = posting_id(c["url"])
        key = f"{site}:{pid}"
        if key not in cache:
            try:
                cache[key] = read_posting(http, site, pid, c, cfg)
            except RateLimited:
                print("review: rate limited twice; stopped. A rerun continues from the cache.")
                break
            except (urllib.error.URLError, ValueError) as e:
                cache[key] = {"missing": True, "error": str(e)}
            cache_p.write_text(json.dumps(cache, ensure_ascii=False))
            time.sleep(cfg.get("http", {}).get("detail_delay_ms", 1000) / 1000)
        out.append(judge(c, cache[key], cfg, ctx["date"]))
    write_jsonl(run / "reviewed.jsonl", out)
    count = {v: sum(1 for o in out if o["verdict"] == v) for v in ("keep", "closed", "drop")}
    print(f"review: keep {count['keep']}, closed {count['closed']}, dropped {count['drop']}")


# ---------- score ----------
def line_score(line, ev):
    for h in ev.get("held", []):
        if rx(h["match"]).search(line) and not (h.get("unless") and rx(h["unless"]).search(line)):
            return h.get("value", 0.5)
    if rx(ev["gap"]).search(line):
        return 0.0
    if rx(ev["strong"]).search(line):
        return 1.0
    if rx(ev["partial"]).search(line):
        return 0.5
    return ev.get("default", 0.5)


def score_one(o, cfg):
    """Gate (pass/conditional/fail) -> criteria (company, pay, employment, location; 100) -> fit (role, required, duties, preferred, process; 100) -> class."""
    S, title = cfg["scoring"], o.get("title", "")
    gate, reason = "pass", ""
    for r in S["gate"].get("fail_title", []):
        if rx(r["match"]).search(title) and not (r.get("unless") and rx(r["unless"]).search(title)):
            gate, reason = "fail", r["why"]
            break
    if gate == "pass" and (o.get("override") or {}).get("action") == "hold":
        gate, reason = "conditional", "held by company override"
    if gate == "pass" and o.get("image_only"):
        gate, reason = "conditional", "image-only body: read the images, then score by hand"
    if gate == "pass":
        for r in S["gate"].get("conditional", []):
            where = " ".join(title if k == "title" else o.get("process", "") if k == "process" else " / ".join(o.get(k) or []) for k in r.get("in", ["required"]))
            if rx(r["match"]).search(where):
                gate, reason = "conditional", r["why"]
                break
    W, F = S["criteria"], S["fit"]
    ev = cfg["evidence"]
    cover = lambda lines: (sum(line_score(x, ev) for x in lines) / len(lines)) if lines else None
    proc = F["process"]["default"]
    for p in F["process"]["rules"]:
        if rx(p["match"]).search(o.get("process", "")):
            proc = p["points"]
            break
    rq, du, pf = cover(o.get("required")), cover(o.get("duties")), cover(o.get("preferred"))
    fit = {"role": F["role"].get(o.get("track"), F["role"].get("default", 8)),
           "required": F["unread"] if rq is None else round(F["required"] * rq), "duties": F["unread"] if du is None else round(F["duties"] * du),
           "preferred": round(F["preferred"] / 2) if pf is None else round(F["preferred"] * pf), "process": proc}
    km = o["km"] if "km" in o else km_from(o.get("location"), cfg)
    loc = W["location"]["unknown"] if km is None else next((pts for lim, pts in W["location"]["bands"] if km <= lim), 0)
    criteria = {"company": W["company"].get(o.get("tier"), W["company"]["unknown"]), "pay": W["pay"]["by_tier"].get(o.get("tier"), W["pay"]["unknown"]),
                "employment": W["employment"]["unknown"], "location": loc}
    fs, cs, K = sum(fit.values()), sum(criteria.values()), S["classes"]
    cls = "excluded" if gate == "fail" else "hold" if gate == "conditional" or fs < K["min_fit"] else ("strategic" if cs >= K["criteria"] else "broad") if fs >= K["fit"] else ("stretch" if cs >= K["criteria"] else "spare")
    return {"gate": gate, "gate_reason": reason, "fit": fit, "criteria": criteria, "F": fs, "C": cs, "class": cls}


def node_score(ctx):
    cfg, run = ctx["cfg"], ctx["run"]
    data = read_jobs(ctx["jobs"])
    by_url = {j["url"]: j for j in data["jobs"]}
    next_id = max([j.get("id", 0) for j in data["jobs"]] + [0]) + 1
    counts = {}
    for o in read_jsonl(run / "reviewed.jsonl"):
        base = {k: o.get(k, "") for k in ("company", "title", "track", "url", "location", "deadline")}
        if o["verdict"] != "keep":
            rec = {**base, "status": "closed" if o["verdict"] == "closed" else "open", "gate": "fail", "gate_reason": o.get("why", ""), "verified": ctx["date"]}
            cls = "closed" if o["verdict"] == "closed" else "excluded"
        else:
            s = score_one(o, cfg)
            cls = s["class"]
            rec = {**base, "status": "open", "verified": ctx["date"], "gate": s["gate"], "gate_reason": s["gate_reason"], "fit": s["fit"], "criteria": s["criteria"],
                   "route": o.get("route"), "route_why": o.get("route_why"), "tier": o.get("tier"), "km": km_from(o.get("location"), cfg), "portfolio": o.get("portfolio", ""), "track_why": o.get("track_why", ""), "process": o.get("process", "")}
            if o.get("image_only"):
                rec.update(image_only=True, image_urls=o.get("image_urls", []))
        counts[cls] = counts.get(cls, 0) + 1
        old = by_url.get(o["url"])
        if old:
            if old.get("score_method") == "reviewed":  # a person re-scored it: keep their scores
                old.update(verified=ctx["date"], status=rec["status"] if rec["status"] == "closed" else old["status"])
            else:
                old.update({**rec, "status": old["status"] if old["status"] in ("applied",) else rec["status"]})
        else:
            data["jobs"].append({"id": next_id, **rec, "score_method": "auto"})
            next_id += 1
    write_jobs(ctx["jobs"], data)
    print("score: " + ", ".join(f"{k} {v}" for k, v in counts.items()))


# ---------- queue ----------
def node_queue(ctx):
    """Three files: queue.csv (auto-apply candidates), big-company.csv (large and mid-size companies; the person prepares these), service-track.csv (the person handles these)."""
    cfg, run = ctx["cfg"], ctx["run"]
    Q = cfg["queue"]
    files = {"auto": run / Q.get("file", "queue.csv"), "big": run / Q.get("big_file", "big-company.csv"), "service": run / Q.get("service_file", "service-track.csv")}
    prev = {r["url"]: r for f in files.values() for r in read_csv(f)}
    tracks, svc = set(Q.get("tracks", [])), set(Q.get("service_tracks", []))
    pool = []
    for j in read_jobs(ctx["jobs"])["jobs"]:
        if j.get("track") not in tracks | svc or not j.get("route"):
            continue
        expired = re.match(r"\d{4}-\d{2}-\d{2}", j.get("deadline") or "") and j["deadline"][:10] < ctx["date"]
        if j["url"] not in prev and (j.get("status") != "open" or j.get("gate") == "fail" or expired):
            continue
        s = score_one({**j, "duties": [], "required": [], "preferred": []}, cfg) if not j.get("fit") else None
        F, C = (sum(j["fit"].values()), sum(j["criteria"].values())) if j.get("fit") else (s["F"], s["C"])
        K = cfg["scoring"]["classes"]
        cls = "closed" if j.get("status") == "closed" else "applied" if j.get("status") == "applied" else "excluded" if j.get("gate") == "fail" else "hold" if j.get("gate") == "conditional" or F < K["min_fit"] else ("strategic" if C >= K["criteria"] else "broad") if F >= K["fit"] else ("stretch" if C >= K["criteria"] else "spare")
        pool.append((j, F, C, cls, posting_id(j["url"])[0]))
    pool.sort(key=lambda p: site_rank(cfg, p[4]))
    keep = []
    for p in pool:
        if not any(k[4] != p[4] and same_job(k[0], p[0], cfg) for k in keep):
            keep.append(p)
    order = {"platform": 0, "write": 1, "homepage": 2, "check": 3}
    keep.sort(key=lambda p: (order.get(p[0]["route"], 9), site_rank(cfg, p[4]), (CLASSES + ["hold", "applied", "closed", "excluded"]).index(p[3]), -(p[1] + p[2])))
    rows = {"auto": [], "big": [], "service": []}
    for j, F, C, cls, site in keep:
        bucket = "big" if j.get("tier") in Q.get("big_tiers", []) else "service" if j.get("portfolio") == "service" or j.get("track") in svc else "auto"
        check = (prev.get(j["url"]) or {}).get("check", "")
        if not check and j.get("status") == "closed":
            check = f"closed (checked {j.get('verified', ctx['date'])})"
        if not check and re.match(r"\d{4}-\d{2}-\d{2}", j.get("deadline") or "") and j["deadline"][:10] < ctx["date"]:
            check = f"closed (checked {ctx['date']}: deadline {j['deadline'][:10]})"
        rows[bucket].append({"track": j["track"], "class": cls, "criteria": C, "fit": F, "company": j["company"], "title": j["title"], "size": j.get("tier", ""), "location": j.get("location", "")[:50],
                             "pay": j.get("pay", ""), "deadline": j.get("deadline", ""), "url": j["url"], "check": check, "route": j["route"], "route_why": j.get("route_why", ""),
                             "career": j.get("career", ""), "employment": j.get("employment", ""), "site": site, "id": j["id"], "portfolio": j.get("portfolio", "")})
    for b, f in files.items():
        write_csv(f, rows[b], QUEUE_COLS)
    print(f"queue: auto {len(rows['auto'])}, big-company {len(rows['big'])}, service-track {len(rows['service'])}")


def node_checklist(ctx):
    cfg, run = ctx["cfg"], ctx["run"]
    rows = [r for r in read_csv(run / cfg["queue"].get("file", "queue.csv")) if not r["check"] and r["route"] == "platform" and r["class"] in CLASSES][: ctx["limit"]]
    att = cfg.get("apply", {}).get("attachments", {})
    lines = [f"# Apply checklist {ctx['date']}", "", f"{len(rows)} postings, {', '.join(cfg.get('sites_order', []))} order. A person approves every submit.", "",
             "Skip and record a reason for: essay or extra questions, a company form or site, a login, a CAPTCHA, a closed posting. Never cancel an application the company has viewed.", ""]
    for i, r in enumerate(rows, 1):
        a = att.get(r["site"], {})
        lines += [f"## {i}. [{r['site']}] {r['company']}: {r['title']}", "",
                  f"- class {r['class']}, fit {r['fit']}, criteria {r['criteria']}, deadline {r['deadline']}", f"- apply page: {apply_url(r['url'])}",
                  f"- expected attachments: resume containing '{a.get('resume_contains', '')}', files {a.get('files', [])}, links containing {a.get('links_contain', [])}",
                  f"- [ ] before submit: `python3 job_apply.py attach-check --config {ctx['config_arg']} --site {r['site']} --resume \"<resume on screen>\" --seen \"<files and links on screen, joined by |>\"`",
                  f"- [ ] after submit: `python3 job_apply.py record --config {ctx['config_arg']} --url {r['url']} --result submitted`", ""]
    (run / "checklist.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"checklist: {len(rows)} postings -> {run / 'checklist.md'}")


# ---------- attach-check ----------
def check_attachments(rule, resume, seen):
    """Return the problems with the attachments shown on the apply form. An empty list means submit is allowed."""
    if not rule:
        return ["no attachment rule for this site in config.apply.attachments"]
    problems = []
    if rule.get("resume_contains") and rule["resume_contains"] not in (resume or ""):
        problems.append(f"resume is not '{rule['resume_contains']}' (screen: {resume or 'none'})")
    files = [x for x in seen if not x.startswith("http")]
    links = [x for x in seen if x.startswith("http")]
    problems += [f"missing file: {f}" for f in rule.get("files", []) if f not in files]
    problems += [f"extra file: {f}" for f in files if f not in rule.get("files", [])]
    problems += [f"missing link containing: {k}" for k in rule.get("links_contain", []) if not any(k in x for x in links)]
    problems += [f"extra link: {x}" for x in links if not any(k in x for k in rule.get("links_contain", []))]
    problems += [f"forbidden: {x}" for bad in rule.get("forbid", []) for x in seen if re.search(bad, x, re.I)]
    return list(dict.fromkeys(problems))


def node_attach_check(ctx):
    a = ctx["args"]
    seen = [x.strip() for x in (a.seen or "").split("|") if x.strip()]
    problems = check_attachments(ctx["cfg"].get("apply", {}).get("attachments", {}).get(a.site), a.resume, seen)
    if problems:
        print("attach-check: do not submit\n  - " + "\n  - ".join(problems))
        return 1
    print(f"attach-check: ok ({a.site}, {len(seen)} attachments)")
    return 0


# ---------- record ----------
def node_record(ctx):
    a, run = ctx["args"], ctx["run"]
    if a.result == "cancelled" and a.viewed != "no":
        print("record: refused. An application the company has viewed (or might have viewed) is never cancelled. Pass --viewed no after checking it is unviewed.")
        return 2
    tag = {"submitted": f"applied {ctx['date']}", "skipped": f"skipped: {a.reason or 'no reason'}", "closed": f"closed (checked {ctx['date']})", "cancelled": f"cancelled {ctx['date']} (unviewed)"}[a.result]
    data = read_jobs(ctx["jobs"])
    job = next((j for j in data["jobs"] if j.get("url") == a.url or (a.url.isdigit() and j.get("id") == int(a.url))), None)
    url = job["url"] if job else a.url
    cfg = ctx["cfg"]
    for f in (cfg["queue"].get("file", "queue.csv"), cfg["queue"].get("big_file", "big-company.csv"), cfg["queue"].get("service_file", "service-track.csv")):
        rows = read_csv(run / f)
        hit = [r for r in rows if r["url"] == url]
        if hit:
            hit[0]["check"] = f"{tag} | {hit[0]['check']}" if hit[0]["check"] and not hit[0]["check"].startswith(tag) else tag
            write_csv(run / f, rows, QUEUE_COLS)
            break
    if job:
        if a.result == "submitted":
            job.update(status="applied", applied_at=ctx["date"], applied_via=posting_id(url)[0])
        elif a.result == "closed":
            job.update(status="closed", verified=ctx["date"])
        elif a.result == "cancelled":
            job.update(status="open")
        job["note"] = " | ".join(x for x in (job.get("note", ""), f"{ctx['date']} {a.result}: {a.reason or ''}".strip()) if x)
        write_jobs(ctx["jobs"], data)
    append_csv(run / "applied.csv", APPLIED_COLS, {"date": ctx["date"], "company": job["company"] if job else "", "title": job["title"] if job else "", "site": posting_id(url)[0], "result": a.result, "reason": a.reason or "", "url": url})
    print(f"record: {url} -> {tag}")
    return 0


# ---------- main ----------
NODES = {"collect": node_collect, "dedupe": node_dedupe, "review": node_review, "score": node_score, "queue": node_queue, "checklist": node_checklist, "attach-check": node_attach_check, "record": node_record}
PIPELINE = ["collect", "dedupe", "review", "score", "queue", "checklist"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("node", choices=list(NODES) + ["run"])
    ap.add_argument("--config", default="config.json", help="settings file (copy config.example.json)")
    ap.add_argument("--data", default=None, help="folder for jobs.json and runs/ (default: config paths.data)")
    ap.add_argument("--date", default=None, help="run folder date, YYYY-MM-DD (default: today, Korea time)")
    ap.add_argument("--quick", action="store_true", help="small check run: 2 queries, 1 page per site")
    ap.add_argument("--limit", type=int, default=10**9, help="at most N postings per node")
    ap.add_argument("--from", dest="start", default="collect", help="run: first node")
    ap.add_argument("--site", help="attach-check: site name")
    ap.add_argument("--resume", default="", help="attach-check: resume name shown on the form")
    ap.add_argument("--seen", default="", help="attach-check: files and links on the form, joined by |")
    ap.add_argument("--url", help="record: posting URL or jobs.json id")
    ap.add_argument("--result", choices=["submitted", "skipped", "closed", "cancelled"], help="record: what happened")
    ap.add_argument("--reason", default="", help="record: why it was skipped, closed, or cancelled")
    ap.add_argument("--viewed", choices=["yes", "no"], help="record --result cancelled: was the application viewed")
    a = ap.parse_args(argv)
    cfg_path = pathlib.Path(a.config)
    if not cfg_path.exists():
        print(f"missing config file: {cfg_path}. Copy config.example.json to config.json and edit it.", file=sys.stderr)
        return 2
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    data = pathlib.Path(a.data or (cfg_path.parent / cfg.get("paths", {}).get("data", "job-data")))
    day = a.date or today()
    run = data / "runs" / day
    run.mkdir(parents=True, exist_ok=True)
    ctx = {"cfg": cfg, "args": a, "date": day, "run": run, "jobs": data / "jobs.json", "quick": a.quick, "limit": a.limit, "config_arg": a.config}
    if a.node == "record" and (not a.url or not a.result):
        print("record needs --url and --result", file=sys.stderr)
        return 2
    if a.node == "attach-check" and not a.site:
        print("attach-check needs --site", file=sys.stderr)
        return 2
    if a.node != "run":
        return NODES[a.node](ctx) or 0
    for n in PIPELINE[PIPELINE.index(a.start):]:
        print(f"-- {n}")
        NODES[n](ctx)
    return 0


if __name__ == "__main__":
    sys.exit(main())
