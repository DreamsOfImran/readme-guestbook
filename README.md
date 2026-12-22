<h1 align="center">✍️ README Guestbook</h1>

<p align="center">
  Let visitors sign a guestbook on your GitHub profile. One click, one issue, and their avatar and message appear on your README.
</p>

<p align="center">
  <a href="https://github.com/DreamsOfImran/readme-guestbook/actions/workflows/ci.yml"><img src="https://github.com/DreamsOfImran/readme-guestbook/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="https://github.com/marketplace/actions/readme-guestbook"><img src="https://img.shields.io/badge/Marketplace-README%20Guestbook-2088FF?logo=githubactions&logoColor=white" alt="Marketplace" /></a>
  <img src="https://img.shields.io/github/license/DreamsOfImran/readme-guestbook" alt="MIT licence" />
  <img src="https://img.shields.io/github/stars/DreamsOfImran/readme-guestbook?style=social" alt="Stars" />
</p>

<p align="center">
  <img src="docs/demo.png" width="640" alt="Guestbook on a GitHub profile" />
  <br />
  <sub>See it live and sign it on <a href="https://github.com/DreamsOfImran">@DreamsOfImran</a>'s profile.</sub>
</p>

## How it works

1. A visitor clicks **Sign my guestbook** on your README. It opens a new issue with a message ready to edit.
2. They write a short message and submit the issue.
3. This action cleans the message, adds it to `guestbook.json` and redraws the guestbook in your README.
4. It commits the change, thanks the visitor in a comment and closes the issue. The whole thing takes about a minute.

## Quick start

**1. Allow workflows to write.** In your profile repo (`github.com/<you>/<you>`): *Settings → Actions → General → Workflow permissions →* **Read and write permissions** → *Save*.

**2. Add the workflow** as `.github/workflows/guestbook.yml`:

```yaml
name: Guestbook

on:
  issues:
    types: [opened]

permissions:
  contents: write
  issues: write

concurrency:
  group: guestbook
  cancel-in-progress: false

jobs:
  sign:
    if: startsWith(github.event.issue.title, 'guestbook')
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v6
      - uses: DreamsOfImran/readme-guestbook@v1
```

**3. Add the button and the guestbook to your README.** Replace both `<you>` with your username:

```html
<p align="center">
  <a href="https://github.com/<you>/<you>/issues/new?title=guestbook%3A%20sign&body=Hi!%20%F0%9F%91%8B">
    <img src="https://img.shields.io/badge/%E2%9C%8D%EF%B8%8F%20Sign%20my%20guestbook-36BCF7?style=for-the-badge" alt="Sign my guestbook" />
  </a>
</p>

<!-- GUESTBOOK:START -->
<p align="center"><i>No signatures yet. Be the first!</i></p>
<!-- GUESTBOOK:END -->
```

That's it. Sign it yourself to try it.

## Inputs

| Input | Default | Description |
|---|---|---|
| `title_prefix` | `guestbook` | Only issues whose title starts with this (any case) count as signatures. Keep it in step with the `if:` line and the button link. |
| `readme` | `README.md` | README holding the `GUESTBOOK` markers |
| `data_file` | `guestbook.json` | Where every signature is stored |
| `max_entries` | `10` | How many of the newest signatures to show |
| `max_length` | `80` | Maximum message length |
| `thank_you` | `Thanks for signing my guestbook! 🎉` | Comment posted before closing the issue |
| `close_issue` | `true` | Comment on and close the issue |
| `blocked_users` | *(empty)* | Comma-separated logins whose issues are closed without a signature |
| `token` | `github.token` | Token used to comment on and close the issue |

Outputs: `action` (`added`, `skipped` or `ignored`) and `login`.

## Safety

Anyone on GitHub can open an issue, so the message is treated as untrusted:

- HTML, links, markdown syntax and `@mentions` are removed, and the message is cut to `max_length`.
- Issue text is read from the event file by a Python script, never placed inside a shell command.
- The README is only changed between the two markers. If they are missing, the run fails and nothing is changed.
- Each person has one entry: signing again replaces their old message.

**Moderation:** add a login to `blocked_users` to ignore it from then on. To remove a message that is already shown, delete it from `guestbook.json` and from the README table.

## FAQ

**Do visitors need a GitHub account?** Yes, signing is opening an issue.

**Will normal issues be touched?** No. Only issues whose title starts with `title_prefix` are handled.

**Two people signed at once. Is that OK?** Yes. The `concurrency` block makes signings wait their turn, and the push is retried if another workflow pushed at the same moment.

## Contributing

Issues and pull requests are welcome. Run the tests with `python3 -m unittest discover -s tests -v` (Python 3 standard library only).

---

<p align="center">If your visitors enjoy it, please ⭐ the repo so others can find it.</p>
