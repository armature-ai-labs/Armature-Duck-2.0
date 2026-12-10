"""Guard the English site's cleanup of upstream promotional media."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[2]
REMOVED_ASSETS = (
    "assets/wechat-group-11.png", "assets/wechat-group-13.png",
    "assets/wechat-group-14.png", "assets/wechat-group-15.png",
    "assets/wechat-group-16.png", "assets/wechat-support.jpg",
    "assets/alipay-support.jpg", "assets/social/bilibili-qr.jpg",
    "assets/social/xiaohongshu-qr.jpg", "assets/social/douyin-qr.jpg",
)


class ReadmeResourceTests(unittest.TestCase):
    def test_promotional_qr_assets_are_removed(self):
        for asset in REMOVED_ASSETS:
            self.assertFalse((ROOT / asset).exists(), asset)

    def test_no_stale_media_links_in_documentation(self):
        forbidden = [Path(asset).name for asset in REMOVED_ASSETS] + [
            "bilibili.com/", "xiaohongshu.com/", "douyin.com/",
            "#-assembly-videos", "#-assembly-video-tutorial",
            "#assembly-tutorials-chinese-language",
        ]
        for path in [*ROOT.glob("*.md"), *ROOT.joinpath("docs").rglob("*.md")]:
            text = path.read_text(encoding="utf-8")
            for item in forbidden:
                self.assertNotIn(item, text, str(path))

    def test_demo_media_links_still_resolve(self):
        for name in ("README.md", "README.reference.md"):
            readme = (ROOT / name).read_text(encoding="utf-8")
            demos = set(re.findall(r'assets/demos/[^"\s)]+\.(?:gif|mp4)', readme))
            self.assertTrue(demos, name)
            self.assertTrue(any(link.endswith(".mp4") for link in demos), name)
            for link in demos:
                self.assertTrue((ROOT / link).is_file(), link)

    def test_credit_and_licensing_remain(self):
        notice = (ROOT / "NOTICE.md").read_text(encoding="utf-8")
        self.assertIn("Mechanical Walker Robo", notice)
        self.assertIn("CC BY-NC-SA 4.0", notice)
        for name in ("README.md", "README.reference.md"):
            self.assertIn("NOTICE.md", (ROOT / name).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
