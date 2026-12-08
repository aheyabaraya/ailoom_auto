"""Offline tests for job_apply.py. All postings are synthetic; no network is used."""
import contextlib
import importlib.util
import io
import json
import pathlib
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("job_apply", HERE / "job_apply.py")
ja = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ja)
CFG = json.loads((HERE / "config.example.json").read_text())


def quiet(fn, *a):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a)


class CollectParsing(unittest.TestCase):
    def test_saramin_card(self):
        page = ('<div class="item_recruit" value="111"><h2 class="job_tit"><a title="AI \uc790\ub3d9\ud654 \ub9e4\ub2c8\uc800 (D-5)" href="#">x</a></h2>'
                '<strong class="corp_name"><a href="/zf_user/company-info/view?csn=ABC" class="x">Example Corp</a></strong>'
                '<div class="job_condition"><span><a>\uc11c\uc6b8</a> <a>\uac15\ub0a8\uad6c</a></span> <span>\uc2e0\uc785</span></div></div>')
        cards = ja.parse_saramin_search(page)
        self.assertEqual(cards[0]["title"], "AI \uc790\ub3d9\ud654 \ub9e4\ub2c8\uc800")
        self.assertEqual(cards[0]["csn"], "ABC")
        self.assertEqual(cards[0]["career_card"], "\uc2e0\uc785")
        self.assertIn("rec_idx=111", cards[0]["url"])

    def test_title_rules(self):
        self.assertEqual(ja.categorize("AI \uc790\ub3d9\ud654 \ub9e4\ub2c8\uc800", CFG)[0], "build")
        self.assertEqual(ja.categorize("\uc11c\ube44\uc2a4 \uae30\ud68d\uc790", CFG)[0], "service")
        self.assertIsNone(ja.categorize("\ubc31\uc5d4\ub4dc \uac1c\ubc1c\uc790", CFG)[0])


class BodyGates(unittest.TestCase):
    def test_card_says_no_experience_but_body_asks_ten_years(self):
        self.assertTrue(ja.body_career("\uc9c0\uc6d0\uc790\uaca9\nIT \uacbd\ub825 10\ub144 \uc774\uc0c1, \ucc45\uc784~\uc218\uc11d\uae09", CFG))

    def test_body_refuses_new_graduates(self):
        self.assertTrue(ja.body_career("\uc2e0\uc785 \ubd88\uac00", CFG))

    def test_new_graduates_in_the_same_line_pass(self):
        self.assertEqual(ja.body_career("\uc2e0\uc785\u00b7\uacbd\ub8253\ub144\u2191 \ubaa8\ub450 \uc9c0\uc6d0 \uac00\ub2a5", CFG), "")

    def test_preferred_years_do_not_fail(self):
        self.assertEqual(ja.body_career("\uc6b0\ub300\uc0ac\ud56d: \uad00\ub828 \uacbd\ub825 3\ub144 \uc774\uc0c1", CFG), "")

    def test_build_duties_use_the_build_portfolio(self):
        o = {"title": "AI \uc790\ub3d9\ud654 \ub9e4\ub2c8\uc800", "track": "build", "duties": ["\uc0ac\ub0b4 \uc5c5\ubb34 \uc790\ub3d9\ud654 \uc6cc\ud06c\ud50c\ub85c\uc6b0 \uad6c\ucd95", "\uc5d0\uc774\uc804\ud2b8 \uac1c\ubc1c \ubc0f \uc6b4\uc601"]}
        self.assertEqual(ja.track_from_body(o, "", CFG)["portfolio"], "build")

    def test_ai_as_a_tool_in_planning_goes_to_service(self):
        o = {"title": "\uc11c\ube44\uc2a4 \uae30\ud68d \ub9e4\ub2c8\uc800", "track": "build", "duties": ["\uc2e0\uaddc \uae30\ub2a5 \uae30\ud68d", "\uc0dd\uc131\ud615 AI\ub97c \ud65c\uc6a9\ud55c \ubb38\uc11c \uc791\uc131"]}
        r = ja.track_from_body(o, "LLM \ud65c\uc6a9", CFG)
        self.assertEqual((r["track"], r["portfolio"]), ("service", "service"))

    def test_planning_portfolio_required_goes_to_service(self):
        o = {"title": "AX \ub9e4\ub2c8\uc800", "track": "build", "duties": ["\uc5c5\ubb34 \uc790\ub3d9\ud654 \uad6c\ucd95"]}
        self.assertEqual(ja.track_from_body(o, "\uc81c\ucd9c\uc11c\ub958: \ud3ec\ud2b8\ud3f4\ub9ac\uc624(\ubb38\uc81c\uc815\uc758>\uac00\uc124>\uac80\uc99d) \ud544\uc218", CFG)["portfolio"], "service")

    def test_location_override_and_image_only(self):
        cfg = json.loads(json.dumps(CFG))
        cfg["locations"]["block"] = "Westtown"
        c = {"site": "wanted", "url": "https://www.wanted.co.kr/wd/1", "company": "Example Corp", "title": "AI \uc790\ub3d9\ud654 \ub9e4\ub2c8\uc800", "track": "build"}
        r = {"status": "open", "company": "Example Corp", "location": "Westtown", "text": "", "images": ["https://img.example.com/a.png"], "route": "platform"}
        out = ja.judge(c, r, cfg, "2026-12-08")
        self.assertEqual(out["verdict"], "keep")
        self.assertTrue(out["image_only"])
        self.assertEqual(ja.judge({**c, "company": "Other Ltd"}, {**r, "company": "Other Ltd"}, cfg, "2026-12-08")["verdict"], "drop")

    def test_past_deadline_is_closed(self):
        c = {"site": "jobkorea", "url": "https://www.jobkorea.co.kr/Recruit/GI_Read/2", "company": "Example Corp", "title": "AX", "track": "build"}
        self.assertEqual(ja.judge(c, {"status": "open", "deadline": "2026-12-01", "text": "x"}, CFG, "2026-12-08")["verdict"], "closed")


class Scoring(unittest.TestCase):
    def test_senior_title_fails_the_gate(self):
        self.assertEqual(ja.score_one({"title": "AX \ud300\uc7a5", "track": "build"}, CFG)["class"], "excluded")

    def test_quadrant(self):
        o = {"title": "AI \uc790\ub3d9\ud654 \ub9e4\ub2c8\uc800", "track": "build", "tier": "large", "km": 5, "required": ["\uc694\uad6c\uc0ac\ud56d \uc815\ub9ac"], "duties": ["\uc5c5\ubb34 \uc790\ub3d9\ud654 \uad6c\ucd95"], "preferred": [], "process": "\ud3ec\ud2b8\ud3f4\ub9ac\uc624 > \uba74\uc811"}
        s = ja.score_one(o, CFG)
        self.assertEqual(s["fit"]["role"], 20)
        self.assertEqual(s["criteria"]["company"], 40)
        self.assertIn(s["class"], ja.CLASSES)


class Flow(unittest.TestCase):
    def ctx(self, tmp, **kw):
        run = pathlib.Path(tmp) / "runs" / "2026-12-08"
        run.mkdir(parents=True, exist_ok=True)
        a = type("A", (), {"site": None, "resume": "", "seen": "", "url": None, "result": None, "reason": "", "viewed": None, **kw})()
        return {"cfg": CFG, "args": a, "date": "2026-12-08", "run": run, "jobs": pathlib.Path(tmp) / "jobs.json", "quick": False, "limit": 10**9, "config_arg": "config.json"}

    def test_dedupe_keeps_the_first_site(self):
        with tempfile.TemporaryDirectory() as tmp:
            ctx = self.ctx(tmp)
            ja.write_jsonl(ctx["run"] / "candidates.jsonl", [
                {"site": "jobkorea", "url": "https://www.jobkorea.co.kr/Recruit/GI_Read/9", "company": "Example Corp", "title": "AI \uc790\ub3d9\ud654 \ub9e4\ub2c8\uc800 \ucc44\uc6a9"},
                {"site": "wanted", "url": "https://www.wanted.co.kr/wd/9", "company": "Example Corp", "title": "AI \uc790\ub3d9\ud654 \ub9e4\ub2c8\uc800"}])
            quiet(ja.node_dedupe, ctx)
            kept = ja.read_jsonl(ctx["run"] / "new.jsonl")
            self.assertEqual([k["site"] for k in kept], ["wanted"])

    def test_queue_buckets_and_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            ctx = self.ctx(tmp)
            base = {"status": "open", "gate": "pass", "route": "platform", "deadline": "2026-12-31", "fit": {"a": 80}, "criteria": {"a": 50}}
            ja.write_jobs(ctx["jobs"], {"about": "", "jobs": [
                {**base, "id": 1, "company": "Big Example", "title": "AX \ub9e4\ub2c8\uc800", "track": "build", "tier": "large", "portfolio": "build", "url": "https://www.wanted.co.kr/wd/1"},
                {**base, "id": 2, "company": "Small Example", "title": "AX \ub9e4\ub2c8\uc800", "track": "build", "tier": "small", "portfolio": "build", "url": "https://www.jobkorea.co.kr/Recruit/GI_Read/2"},
                {**base, "id": 3, "company": "Tiny Example", "title": "AI \ube4c\ub354", "track": "build", "tier": "micro", "portfolio": "build", "url": "https://www.wanted.co.kr/wd/3"},
                {**base, "id": 4, "company": "Plan Example", "title": "\uc11c\ube44\uc2a4 \uae30\ud68d", "track": "service", "tier": "small", "portfolio": "service", "url": "https://www.wanted.co.kr/wd/4"}]})
            quiet(ja.node_queue, ctx)
            auto = ja.read_csv(ctx["run"] / "queue.csv")
            self.assertEqual([r["id"] for r in auto], ["3", "2"])  # wanted before jobkorea
            self.assertEqual([r["id"] for r in ja.read_csv(ctx["run"] / "big-company.csv")], ["1"])
            self.assertEqual([r["id"] for r in ja.read_csv(ctx["run"] / "service-track.csv")], ["4"])
            self.assertEqual(quiet(ja.node_record, self.ctx(tmp, url="https://www.wanted.co.kr/wd/3", result="cancelled")), 2)
            self.assertEqual(quiet(ja.node_record, self.ctx(tmp, url="https://www.wanted.co.kr/wd/3", result="submitted")), 0)
            jobs = ctx["jobs"].read_text().splitlines()
            self.assertTrue(any('"id": 3' in line and '"applied"' in line for line in jobs))
            self.assertTrue(ja.read_csv(ctx["run"] / "queue.csv")[0]["check"].startswith("applied"))
            self.assertEqual(ja.read_csv(ctx["run"] / "applied.csv")[0]["result"], "submitted")


class Attachments(unittest.TestCase):
    rule = CFG["apply"]["attachments"]["jobkorea"]

    def test_exact_set_passes(self):
        self.assertEqual(ja.check_attachments(self.rule, "Default resume", ["portfolio.pptx", "https://portfolio.example.com/a"]), [])

    def test_wrong_set_is_refused(self):
        p = ja.check_attachments(self.rule, "Old resume", ["portfolio.pdf"])
        self.assertTrue(any("resume" in x for x in p) and any("missing file" in x for x in p) and any("forbidden" in x for x in p))

    def test_site_without_rule_is_refused(self):
        self.assertTrue(ja.check_attachments(None, "x", []))


class Example(unittest.TestCase):
    def test_example_output_matches(self):
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(HERE / "examples" / "input" / "runs", pathlib.Path(tmp) / "runs")
            for node in ("score", "queue", "checklist"):
                quiet(ja.main, [node, "--config", str(HERE / "examples" / "config.json"), "--data", tmp, "--date", "2026-12-08"])
            run = pathlib.Path(tmp) / "runs" / "2026-12-08"
            for name in ("queue.csv", "big-company.csv", "service-track.csv"):
                self.assertEqual((run / name).read_text(), (HERE / "examples" / "expected" / name).read_text(), name)


class Help(unittest.TestCase):
    def test_missing_config_exits_2(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(ja.main(["queue", "--config", "does-not-exist.json"]), 2)


if __name__ == "__main__":
    unittest.main()
