"""Regression tests for the repository's English localization guard."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "check_localization.py"
spec = importlib.util.spec_from_file_location("check_localization", SCRIPT)
localization = importlib.util.module_from_spec(spec)
spec.loader.exec_module(localization)


class LocalizationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.policy = self.root / "exceptions.json"
        self.data = {"vendor_prefixes": ["vendor/"], "source_snapshots": {}, "speech_tokens": {}}
        self.paths = []
        for name, value in (("ROOT", self.root), ("POLICY", self.policy)):
            swap = patch.object(localization, name, value)
            swap.start()
            self.addCleanup(swap.stop)
        swap = patch.object(localization, "files", lambda: self.paths)
        swap.start()
        self.addCleanup(swap.stop)

    def put(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        self.paths.append(path)
        return path

    def check(self):
        self.policy.write_text(json.dumps(self.data), encoding="utf-8")
        return localization.check()

    def test_english_text_passes(self):
        self.put("README.md", "# English documentation\n")
        self.assertEqual(self.check(), [])

    def test_untranslated_prose_fails(self):
        self.put("README.md", "# \u8c03\u8bd5\n")
        self.assertEqual(len(self.check()), 1)

    def test_untranslated_filename_fails_even_for_binary(self):
        path = self.root / "\u56fe.png"
        path.write_bytes(b"\xff\x00")
        self.paths.append(path)
        self.assertIn("untranslated filename", self.check()[0])

    def test_upstream_vendor_text_is_preserved(self):
        self.put("vendor/unicode.py", "value = '\u56fe'\n")
        self.assertEqual(self.check(), [])

    def test_speech_exception_only_allows_exact_reviewed_token(self):
        token = "'\u5750\u4e0b'"
        path = self.put("speech.py", "command = " + token + "\n")
        self.data["speech_tokens"]["speech.py"] = [hashlib.sha256(token.encode()).hexdigest()]
        self.assertEqual(self.check(), [])
        path.write_text(path.read_text() + "label = '\u8c03\u8bd5'\n")
        self.assertEqual(len(self.check()), 1)

    def test_comments_are_not_covered_by_speech_exception(self):
        token = "'\u5750\u4e0b'"
        self.put("speech.py", "command = " + token + "  # \u8c03\u8bd5\n")
        self.data["speech_tokens"]["speech.py"] = [localization.digest(token)]
        self.assertEqual(len(self.check()), 1)

    def test_patch_context_is_preserved_but_added_text_is_checked(self):
        path = self.put("port.patch", " \u8c03\u8bd5\n-\u8c03\u8bd5\n+Debug\n")
        self.assertEqual(self.check(), [])
        path.write_text(path.read_text() + "+\u8c03\u8bd5\n")
        self.assertEqual(len(self.check()), 1)

    def test_source_snapshot_requires_review_when_changed(self):
        path = self.put("snapshot.json", '{"title":"\u8c03\u8bd5"}\n')
        self.data["source_snapshots"]["snapshot.json"] = localization.digest(path.read_text())
        self.assertEqual(self.check(), [])
        path.write_text(path.read_text() + "\n")
        self.assertIn("snapshot changed", self.check()[0])

    def test_chinese_page_locale_fails(self):
        self.put("index.html", '<html lang="zh-CN"><p>English content</p></html>')
        self.assertIn("Chinese page locale", self.check()[0])

    def test_deleted_index_entries_are_ignored(self):
        self.paths.append(self.root / "deleted.md")
        self.assertEqual(self.check(), [])


if __name__ == "__main__":
    unittest.main()
