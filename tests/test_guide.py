import copy
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from render_guide import render_html  # noqa: E402
from validate_guide import validate_data  # noqa: E402

EXTERNAL_ASSET_RE = re.compile(r"""(?:src|href)\s*=\s*["']https?://""", re.IGNORECASE)


class RepoSpeedGuideTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tadpole = json.loads((ROOT / "examples/tadpole.guide.json").read_text(encoding="utf-8"))
        self.recruitops = json.loads((ROOT / "examples/recruitops.guide.json").read_text(encoding="utf-8"))

    def test_learning_example_validates_and_renders_offline(self) -> None:
        errors, warnings, stats = validate_data(self.tadpole)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])
        self.assertEqual(stats["flows"], 2)
        out = render_html(self.tadpole)
        self.assertEqual(EXTERNAL_ASSET_RE.findall(out), [])
        self.assertIn('lang="zh-CN"', out)
        self.assertIn("EVOLUTION &amp; EMPIRICAL EVIDENCE", out)

    def test_product_example_validates_and_renders_offline(self) -> None:
        errors, warnings, stats = validate_data(self.recruitops)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])
        self.assertEqual(stats["flows"], 2)
        out = render_html(self.recruitops)
        self.assertEqual(EXTERNAL_ASSET_RE.findall(out), [])
        self.assertIn("END-TO-END JOURNEY &amp; HARD BOUNDARIES", out)

    def test_english_ui_mode_renders_english_chrome(self) -> None:
        en_data = copy.deepcopy(self.recruitops)
        en_data["meta"]["lang"] = "en"
        out = render_html(en_data)
        self.assertIn('lang="en"', out)
        self.assertIn("30s Overview", out)
        self.assertIn("Live Narration (Plain English)", out)
        self.assertIn("100% offline single-file HTML", out)

    def test_repo_path_verification_catches_fabricated_paths(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            (repo / "src").mkdir()
            (repo / "src/app.py").write_text("print('ok')\n", encoding="utf-8")

            bad = copy.deepcopy(self.tadpole)
            bad["live_panel"]["flows"][0]["nodes"][0]["files"] = ["src/app.py", "src/ghost.py"]
            errors, _, stats = validate_data(bad, repo_root=repo)
            self.assertGreater(stats["paths_checked"], 0)
            self.assertTrue(any("src/ghost.py" in e for e in errors))

    def test_secret_hygiene_blocks_api_keys(self) -> None:
        bad = copy.deepcopy(self.recruitops)
        bad["roadmap"]["quickstart"]["cmd"] += "\nexport KEY=sk-1234567890abcdef1234567890"
        errors, _, _ = validate_data(bad)
        self.assertTrue(any("secret-hygiene" in e for e in errors))

    def test_broken_graph_reference_blocked(self) -> None:
        bad = copy.deepcopy(self.tadpole)
        bad["live_panel"]["flows"][0]["edges"][0]["to"] = "nonexistent_node"
        errors, _, _ = validate_data(bad)
        self.assertTrue(any("unknown node" in e for e in errors))

    def test_xss_and_script_breakout_escaped(self) -> None:
        xss = copy.deepcopy(self.recruitops)
        xss["meta"]["hero_title"] = '</script><img src=x onerror=alert(1)>'
        xss["live_panel"]["flows"][0]["nodes"][0]["title"] = "<script>alert(1)</script>"
        out = render_html(xss)
        self.assertNotIn("</script><img", out)
        self.assertNotIn("<script>alert(1)</script>", out)
        self.assertIn("<\\/script>", out)


if __name__ == "__main__":
    unittest.main()
