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
        self.example_files = sorted((ROOT / "examples").glob("*.guide.json"))
        self.hindsight_en = json.loads((ROOT / "examples/hindsight.en.guide.json").read_text(encoding="utf-8"))
        self.paperclip_en = json.loads((ROOT / "examples/paperclip.en.guide.json").read_text(encoding="utf-8"))

    def test_all_bundled_examples_validate_and_render_offline(self) -> None:
        self.assertGreaterEqual(len(self.example_files), 6)
        for path in self.example_files:
            with self.subTest(example=path.name):
                data = json.loads(path.read_text(encoding="utf-8"))
                errors, warnings, stats = validate_data(data)
                self.assertEqual(errors, [], f"Errors in {path.name}: {errors}")
                self.assertEqual(warnings, [], f"Warnings in {path.name}: {warnings}")
                self.assertEqual(stats["flows"], 2)
                out = render_html(data)
                self.assertEqual(EXTERNAL_ASSET_RE.findall(out), [])

    def test_english_and_chinese_chrome_render(self) -> None:
        en_out = render_html(self.hindsight_en)
        self.assertIn('lang="en"', en_out)
        self.assertIn("30s Overview", en_out)
        self.assertIn("100% offline single-file HTML", en_out)

        zh_data = json.loads((ROOT / "examples/laya.zh.guide.json").read_text(encoding="utf-8"))
        zh_out = render_html(zh_data)
        self.assertIn('lang="zh-CN"', zh_out)
        self.assertIn("30秒速览", zh_out)
        self.assertIn("100% 离线单文件 HTML", zh_out)

    def test_repo_path_verification_catches_fabricated_paths(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            (repo / "src").mkdir()
            (repo / "src/app.py").write_text("print('ok')\n", encoding="utf-8")

            bad = copy.deepcopy(self.hindsight_en)
            bad["live_panel"]["flows"][0]["nodes"][0]["files"] = ["src/app.py", "src/ghost.py"]
            errors, _, stats = validate_data(bad, repo_root=repo)
            self.assertGreater(stats["paths_checked"], 0)
            self.assertTrue(any("src/ghost.py" in e for e in errors))

    def test_secret_hygiene_blocks_api_keys(self) -> None:
        bad = copy.deepcopy(self.paperclip_en)
        bad["roadmap"]["quickstart"]["cmd"] += "\nexport KEY=sk-1234567890abcdef1234567890"
        errors, _, _ = validate_data(bad)
        self.assertTrue(any("secret-hygiene" in e for e in errors))

    def test_broken_graph_reference_blocked(self) -> None:
        bad = copy.deepcopy(self.hindsight_en)
        bad["live_panel"]["flows"][0]["edges"][0]["to"] = "nonexistent_node"
        errors, _, _ = validate_data(bad)
        self.assertTrue(any("unknown node" in e for e in errors))

    def test_xss_and_script_breakout_escaped(self) -> None:
        xss = copy.deepcopy(self.paperclip_en)
        xss["meta"]["hero_title"] = '</script><img src=x onerror=alert(1)>'
        xss["live_panel"]["flows"][0]["nodes"][0]["title"] = "<script>alert(1)</script>"
        out = render_html(xss)
        self.assertNotIn("</script><img", out)
        self.assertNotIn("<script>alert(1)</script>", out)
        self.assertIn("<\\/script>", out)


if __name__ == "__main__":
    unittest.main()
