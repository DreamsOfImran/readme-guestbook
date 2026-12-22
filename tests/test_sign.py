import json
import os
import shutil
import stat
import subprocess
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FIXTURE = os.path.join(ROOT, "tests", "fixtures", "README.md")


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


class Sign(unittest.TestCase):
    """Runs src/sign.sh against a real clone of a local bare remote."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.remote = os.path.join(self.tmp, "remote.git")
        self.work = os.path.join(self.tmp, "work")
        git(self.tmp, "init", "-q", "--bare", "-b", "main", self.remote)
        seed = os.path.join(self.tmp, "seed")
        git(self.tmp, "clone", "-q", self.remote, seed)
        shutil.copy(FIXTURE, os.path.join(seed, "README.md"))
        git(seed, "add", "README.md")
        git(seed, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init")
        git(seed, "push", "-q", "origin", "HEAD:main")
        git(self.tmp, "clone", "-q", self.remote, self.work)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def sign(self, login="octocat", body="Hello!"):
        event = os.path.join(self.tmp, "event.json")
        with open(event, "w") as f:
            json.dump({"issue": {"title": "guestbook: sign", "body": body, "user": {"login": login}}}, f)
        out = os.path.join(self.tmp, "out.txt")
        open(out, "w").close()
        env = {**os.environ, "GITHUB_EVENT_PATH": event, "GITHUB_OUTPUT": out}
        r = subprocess.run(["bash", os.path.join(ROOT, "src", "sign.sh")], cwd=self.work, env=env,
                           capture_output=True, text=True)
        return r, open(out).read()

    def remote_file(self, name):
        return git(self.remote, "show", f"main:{name}")

    def test_sign_pushes_entry(self):
        r, out = self.sign()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("action=added", out)
        self.assertIn("| Hello! |", self.remote_file("README.md"))
        self.assertEqual(json.loads(self.remote_file("guestbook.json"))[0]["login"], "octocat")

    def test_resign_same_message_succeeds(self):
        self.sign()
        r, out = self.sign()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(out.count("action=added"), 1)
        self.assertEqual(len(json.loads(self.remote_file("guestbook.json"))), 1)

    def test_starts_from_latest_remote(self):
        # another signing landed after this checkout was made
        other = os.path.join(self.tmp, "other")
        git(self.tmp, "clone", "-q", self.remote, other)
        self.work, saved = other, self.work
        self.sign(login="first")
        self.work = saved
        r, _ = self.sign(login="second")
        self.assertEqual(r.returncode, 0, r.stderr)
        logins = [e["login"] for e in json.loads(self.remote_file("guestbook.json"))]
        self.assertEqual(logins, ["second", "first"])

    def test_retries_after_rejected_push(self):
        hook = os.path.join(self.remote, "hooks", "pre-receive")
        marker = os.path.join(self.tmp, "rejected-once")
        with open(hook, "w") as f:
            f.write(f'#!/bin/sh\nif [ ! -e "{marker}" ]; then touch "{marker}"; exit 1; fi\nexit 0\n')
        os.chmod(hook, os.stat(hook).st_mode | stat.S_IEXEC)
        r, out = self.sign()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.exists(marker))
        self.assertIn("| Hello! |", self.remote_file("README.md"))
        self.assertEqual(out.count("action="), 1)

    def test_ignored_issue_changes_nothing(self):
        event = os.path.join(self.tmp, "event.json")
        with open(event, "w") as f:
            json.dump({"issue": {"title": "bug", "body": "x", "user": {"login": "octocat"}}}, f)
        out = os.path.join(self.tmp, "out.txt")
        open(out, "w").close()
        r = subprocess.run(["bash", os.path.join(ROOT, "src", "sign.sh")], cwd=self.work,
                           env={**os.environ, "GITHUB_EVENT_PATH": event, "GITHUB_OUTPUT": out},
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("action=ignored", open(out).read())
        self.assertEqual(git(self.remote, "rev-list", "--count", "main").strip(), "1")


if __name__ == "__main__":
    unittest.main()
