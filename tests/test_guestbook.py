import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import guestbook as gb  # noqa: E402

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "README.md")


class Clean(unittest.TestCase):
    def test_strips_html(self):
        self.assertEqual(gb.clean("<img src=x onerror=alert(1)>hi", 80), "hi")

    def test_strips_links(self):
        self.assertEqual(gb.clean("see https://evil.example/x and www.spam.io now", 80), "see and now")

    def test_strips_markdown(self):
        self.assertEqual(gb.clean("[click](http://x) | **bold** `code`", 80), "click bold code")

    def test_breaks_mentions(self):
        self.assertEqual(gb.clean("hey @octocat", 80), "hey @ octocat")

    def test_empty_becomes_wave(self):
        self.assertEqual(gb.clean("", 80), "👋")
        self.assertEqual(gb.clean("   \n ", 80), "👋")

    def test_clean_none_body(self):
        self.assertEqual(gb.clean(None, 80), "👋")

    def test_caps_length(self):
        self.assertEqual(len(gb.clean("a" * 500, 80)), 80)
        self.assertEqual(len(gb.clean("a" * 500, 20)), 20)

    def test_keeps_emoji_and_punctuation(self):
        self.assertEqual(gb.clean("Great work on kind! 🚀", 80), "Great work on kind! 🚀")


class Entries(unittest.TestCase):
    def test_resign_replaces(self):
        e = gb.add([{"login": "a", "message": "old", "date": "d"}, {"login": "b", "message": "m", "date": "d"}], "a", "new", "d2")
        self.assertEqual([x["login"] for x in e], ["a", "b"])
        self.assertEqual(e[0]["message"], "new")

    def test_render_count_and_rows(self):
        e = [{"login": "a", "message": "new", "date": "d"}, {"login": "b", "message": "m", "date": "d"}]
        out = gb.render(e, 10)
        self.assertTrue(out.startswith(gb.START) and out.endswith(gb.END))
        self.assertIn("<b>2</b> visitors", out)
        self.assertIn("| new |", out)
        self.assertIn("<b>1</b> visitor signed", gb.render(e[:1], 10))
        self.assertNotIn("| m |", gb.render(e, 1))

    def test_render_empty(self):
        self.assertIn("No signatures yet", gb.render([], 10))


class Readme(unittest.TestCase):
    def test_update_readme_replaces_block(self):
        text = open(FIXTURE).read()
        out = gb.update_readme(text, f"{gb.START}\nX\n{gb.END}")
        self.assertIn("\nX\n", out)
        self.assertTrue(out.startswith("# Hi there") and out.rstrip().endswith("Bye"))

    def test_update_readme_missing_markers(self):
        with self.assertRaises(ValueError):
            gb.update_readme("# no markers", "x")


class ShouldHandle(unittest.TestCase):
    def test_should_handle(self):
        issue = lambda title, login="octocat": {"title": title, "user": {"login": login}}  # noqa: E731
        self.assertEqual(gb.should_handle(issue("Guestbook: Sign"), "guestbook", set()), "add")
        self.assertEqual(gb.should_handle(issue("bug report"), "guestbook", set()), "ignore")
        self.assertEqual(gb.should_handle(issue("guestbook: sign", "Spammer"), "guestbook", {"spammer"}), "skip")


class Main(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        shutil.copy(FIXTURE, os.path.join(self.dir, "README.md"))
        self.out = os.path.join(self.dir, "out.txt")

    def tearDown(self):
        shutil.rmtree(self.dir)

    def run_main(self, login="octocat", title="guestbook: sign", body="Hello! https://spam.io", blocked=""):
        event = os.path.join(self.dir, "event.json")
        with open(event, "w") as f:
            json.dump({"issue": {"title": title, "body": body, "user": {"login": login}}}, f)
        env = {
            "GITHUB_EVENT_PATH": event, "GITHUB_OUTPUT": self.out,
            "GB_TITLE_PREFIX": "guestbook", "GB_README": os.path.join(self.dir, "README.md"),
            "GB_DATA_FILE": os.path.join(self.dir, "guestbook.json"),
            "GB_MAX_ENTRIES": "10", "GB_MAX_LENGTH": "80", "GB_BLOCKED_USERS": blocked,
        }
        with mock.patch.dict(os.environ, env):
            gb.main()
        return open(self.out).read() if os.path.exists(self.out) else ""

    def test_main_end_to_end(self):
        out = self.run_main()
        self.assertIn("action=added", out)
        self.assertIn("login=octocat", out)
        readme = open(os.path.join(self.dir, "README.md")).read()
        self.assertIn("<b>1</b> visitor", readme)
        self.assertNotIn("spam.io", readme)
        self.assertEqual(len(json.load(open(os.path.join(self.dir, "guestbook.json")))), 1)

    def test_main_blocked(self):
        before = open(os.path.join(self.dir, "README.md")).read()
        out = self.run_main(login="Spammer", blocked="someone, spammer")
        self.assertIn("action=skipped", out)
        self.assertEqual(open(os.path.join(self.dir, "README.md")).read(), before)
        self.assertFalse(os.path.exists(os.path.join(self.dir, "guestbook.json")))

    def test_main_ignores_other_issues(self):
        out = self.run_main(title="bug: broken link")
        self.assertIn("action=ignored", out)
        self.assertFalse(os.path.exists(os.path.join(self.dir, "guestbook.json")))

    def test_bad_login(self):
        with self.assertRaises(SystemExit):
            self.run_main(login="a/b")

    def test_main_missing_markers_writes_nothing(self):
        with open(os.path.join(self.dir, "README.md"), "w") as f:
            f.write("# no markers\n")
        with self.assertRaises(SystemExit):
            self.run_main()
        self.assertFalse(os.path.exists(os.path.join(self.dir, "guestbook.json")))


if __name__ == "__main__":
    unittest.main()
