"""Add a guestbook entry from a GitHub issue event and redraw the guestbook block in a README.

Configured through environment variables (set by action.yml):
  GITHUB_EVENT_PATH, GITHUB_OUTPUT, GB_TITLE_PREFIX, GB_README, GB_DATA_FILE,
  GB_MAX_ENTRIES, GB_MAX_LENGTH, GB_BLOCKED_USERS
Writes step outputs `action` (added | skipped | ignored) and `login`.
"""
import json
import os
import re
import sys
from datetime import datetime, timezone

START, END = "<!-- GUESTBOOK:START -->", "<!-- GUESTBOOK:END -->"
LOGIN_RE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})")


def clean(text, max_len):
    """Issue text is untrusted: drop HTML, links and markdown syntax so it renders as plain text."""
    text = re.sub(r"<[^>]*>", " ", text or "")
    text = re.sub(r"(?i)\b(?:https?://|www\.)\S+", " ", text)
    text = re.sub(r"[<>\[\]()|`*_~#\\{}=]", " ", text)
    text = re.sub(r"@(\w)", r"@ \1", text)  # no @mentions
    text = " ".join(text.split())
    if len(text) > max_len:
        text = text[:max_len - 1].rstrip() + "…"
    return text or "👋"


def add(entries, login, message, when):
    # one entry per visitor: signing again replaces the old message
    return [{"login": login, "message": message, "date": when}] + [e for e in entries if e["login"] != login]


def render(entries, shown):
    if not entries:
        return f'{START}\n<p align="center"><i>No signatures yet. Be the first!</i></p>\n{END}'
    rows = [
        f'| <a href="https://github.com/{e["login"]}"><img src="https://github.com/{e["login"]}.png?size=64" width="32" height="32" alt="{e["login"]}" /></a> '
        f'| [@{e["login"]}](https://github.com/{e["login"]}) | {e["message"]} | {e["date"]} |'
        for e in entries[:shown]
    ]
    total = len(entries)
    return "\n".join([
        START,
        f'<p align="center"><b>{total}</b> visitor{"s" if total != 1 else ""} signed so far</p>',
        "",
        "| | Visitor | Message | Date |",
        "|:-:|:--|:--|:-:|",
        *rows,
        END,
    ])


def update_readme(text, block):
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
        raise ValueError(f"guestbook markers missing: add {START} and {END} to your README")
    head, rest = text.split(START)
    _, tail = rest.split(END)
    return head + block + tail


def should_handle(issue, prefix, blocked):
    if not (issue.get("title") or "").strip().lower().startswith(prefix.lower()):
        return "ignore"
    return "skip" if issue["user"]["login"].lower() in blocked else "add"


def _output(**values):
    with open(os.environ.get("GITHUB_OUTPUT") or os.devnull, "a") as f:
        for k, v in values.items():
            f.write(f"{k}={v}\n")


def main():
    env = os.environ
    with open(env["GITHUB_EVENT_PATH"]) as f:
        issue = json.load(f)["issue"]
    login = issue["user"]["login"]
    if not LOGIN_RE.fullmatch(login):
        sys.exit(f"readme-guestbook: unexpected login {login!r}")
    blocked = {u.strip().lower() for u in (env.get("GB_BLOCKED_USERS") or "").split(",") if u.strip()}
    decision = should_handle(issue, env.get("GB_TITLE_PREFIX") or "guestbook", blocked)
    if decision != "add":
        _output(action={"ignore": "ignored", "skip": "skipped"}[decision], login=login)
        return
    readme_path, data_path = env.get("GB_README") or "README.md", env.get("GB_DATA_FILE") or "guestbook.json"
    entries = json.load(open(data_path)) if os.path.exists(data_path) else []
    entries = add(entries, login, clean(issue.get("body"), int(env.get("GB_MAX_LENGTH") or 80)),
                  datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    try:  # build the new README before writing anything, so a bad README changes nothing
        readme = update_readme(open(readme_path).read(), render(entries, int(env.get("GB_MAX_ENTRIES") or 10)))
    except ValueError as e:
        sys.exit(f"readme-guestbook: {e}")
    with open(data_path, "w") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)
        f.write("\n")
    with open(readme_path, "w") as f:
        f.write(readme)
    _output(action="added", login=login)


if __name__ == "__main__":
    main()
