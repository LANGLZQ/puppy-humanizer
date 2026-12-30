import os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from humanizercore.core import (analyze, rewrite, diff_text, batch_rewrite,
                                split_sentences, DEMO_TEXT, STYLES)

NORMAL = ("昨天去菜市场买了两斤排骨，老板说今天的冬瓜便宜，我就顺手带了一个。"
          "回家炖了四十分钟，汤有点淡，下次记得早点放盐。孩子倒是吃得很香，连喝了两碗。")

class TestAnalyze(unittest.TestCase):
    def test_demo_high_score(self):
        r = analyze(DEMO_TEXT)
        self.assertGreaterEqual(r["score"], 70)
        self.assertEqual(r["verdict"], "明显AI腔")
        rules = {f["rule"] for f in r["findings"]}
        self.assertIn("套话开头结尾", rules)
        self.assertIn("AI黑话", rules)
    def test_normal_text_low_score(self):
        r = analyze(NORMAL)
        self.assertLess(r["score"], 20)
    def test_findings_have_samples_and_suggestions(self):
        r = analyze(DEMO_TEXT)
        for f in r["findings"]:
            self.assertTrue(f["samples"] and f["suggestion"] and f["count"] >= 1)
    def test_stats_computed(self):
        r = analyze(NORMAL)
        self.assertEqual(r["stats"]["sentences"], 3)
        self.assertGreater(r["stats"]["chars"], 50)
        self.assertGreater(r["stats"]["avg_sentence_len"], 10)
    def test_empty_raises(self):
        with self.assertRaises(ValueError):
            analyze("   ")
    def test_english_ai_words(self):
        r = analyze("Furthermore, we leverage a robust framework to delve "
                    "into this crucial and pivotal landscape.")
        self.assertIn("英文AI词", {f["rule"] for f in r["findings"]})
    def test_dash_and_exclaim_density(self):
        text = "他来了——带着礼物——笑着说——真好！太好了！真棒！开心！快乐！"
        rules = {f["rule"] for f in analyze(text)["findings"]}
        self.assertIn("破折号过多", rules)
        self.assertIn("感叹号过多", rules)
    def test_no_double_count_overlapping(self):
        r = analyze("这彰显了实力，也彰显了底气。")
        f = [x for x in r["findings"] if x["rule"] == "空泛升华"][0]
        self.assertEqual(f["count"], 2)

class TestRewrite(unittest.TestCase):
    def test_rewrite_removes_cliches_and_jargon(self):
        r = rewrite(DEMO_TEXT)
        for w in ("众所周知", "值得注意的是", "赋能", "底层逻辑", "未来可期",
                  "希望对你有所帮助"):
            self.assertNotIn(w, r["text"])
        self.assertLess(r["after"]["score"], r["before"]["score"])
        self.assertTrue(r["fixes"])
    def test_rewrite_keeps_core_facts(self):
        r = rewrite("众所周知，这款手机电池是5000毫安，售价1999元，未来可期。")
        self.assertIn("5000毫安", r["text"])
        self.assertIn("1999元", r["text"])
    def test_styles_all_work(self):
        for style in STYLES:
            r = rewrite(DEMO_TEXT, style)
            self.assertTrue(r["text"], style)
            self.assertEqual(r["style"], style)
    def test_colloquial_style_words(self):
        r = rewrite("因此我们需要购买新设备，然而预算有限。", "口语")
        self.assertIn("所以", r["text"])
        self.assertIn("不过", r["text"])
    def test_bad_style_raises(self):
        with self.assertRaises(ValueError):
            rewrite("你好。", "火星文")
    def test_long_sentence_split(self):
        text = ("这个方案先在三个城市试点，收集用户反馈之后再调整价格和服务流程，"
                "但是团队人手不够，所以第二阶段只能推迟到明年春天再正式上线推广。")
        r = rewrite(text)
        self.assertGreaterEqual(len(split_sentences(r["text"])), 2)
    def test_diff_shows_changes(self):
        r = rewrite(DEMO_TEXT)
        d = diff_text(DEMO_TEXT, r["text"])
        self.assertIn("原文", d)
        self.assertIn("改写后", d)
        self.assertTrue(any(line.startswith("-") for line in d.splitlines()))
    def test_batch_partial_failure(self):
        results = batch_rewrite([("a.txt", DEMO_TEXT), ("b.txt", "  "),
                                 ("c.txt", NORMAL)])
        self.assertEqual([r["ok"] for r in results], [True, False, True])

class TestCli(unittest.TestCase):
    def test_cli_demo_check_rewrite_batch(self):
        from humanizercore.cli import main
        self.assertEqual(main(["demo"]), 0)
        self.assertEqual(main(["version"]), 0)
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "in.txt")
            with open(src, "w", encoding="utf-8") as f:
                f.write(DEMO_TEXT)
            self.assertEqual(main(["check", src]), 0)
            self.assertEqual(main(["check", src, "--json"]), 0)
            self.assertEqual(main(["check", src, "--threshold", "45"]), 2)
            out = os.path.join(d, "out.txt")
            self.assertEqual(main(["rewrite", src, "--style", "口语",
                                   "--out", out, "--diff"]), 0)
            self.assertNotIn("赋能", open(out, encoding="utf-8").read())
            indir = os.path.join(d, "in"); os.makedirs(indir)
            for name in ("a.txt", "b.md"):
                with open(os.path.join(indir, name), "w", encoding="utf-8") as f:
                    f.write(DEMO_TEXT)
            outdir = os.path.join(d, "outdir")
            self.assertEqual(main(["batch", indir, "--out-dir", outdir]), 0)
            self.assertEqual(len(os.listdir(outdir)), 2)

if __name__ == "__main__":
    unittest.main()

import sys as _s; _s.path.insert(0,str(__import__("pathlib").Path(__file__).resolve().parents[1]))
from humanizercore.core import voice_profile, check_facts
class VoiceFactsTest(unittest.TestCase):
    def test_voice_profile(self):
        p=voice_profile("我写东西喜欢短句。就这样。偶尔用破折号——真的偶尔。逗号也少用，基本靠句号断。"*3)
        self.assertIn("avg_sentence_len",p); self.assertGreater(p["chars"],50)
    def test_voice_short_rejected(self):
        with self.assertRaises(ValueError): voice_profile("太短")
    def test_check_facts(self):
        self.assertTrue(check_facts("2026年增长了30%，用了Python。","用了Python，2026年增长30%。")["ok"])
        r=check_facts("增长30%","增长45%")
        self.assertFalse(r["ok"]); self.assertIn("45%",r["added"])
