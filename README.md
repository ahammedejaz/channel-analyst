# Channel Analyst

Ask Claude Code or Codex about **your own YouTube channel**: which Shorts kept people watching, where viewers leave, how launches compare, and what to test next.

> Which of my last 8 Shorts kept viewers longest, and at which second do they leave?

- **Read-only.** It cannot upload, edit, delete or post.
- **Private.** It runs on your computer. The sign-in stays in your system's password store, and there is no server in between. [Privacy](PRIVACY.md)
- **Free.** You use your own free Google Cloud client.

## Add it

**Claude Code** (in a session)
```
/plugin marketplace add ahammedejaz/channel-analyst
/plugin install channel-analyst@channel-analyst
```

**Codex** (in a terminal)
```
codex plugin marketplace add ahammedejaz/channel-analyst
codex plugin add channel-analyst@channel-analyst
```

Restart the app, then say: **"Set up Channel Analyst."** It installs itself, walks you through Google step by step and opens the sign-in. To look around first, say: "Show me Channel Analyst with the demo channel."

You need macOS or Linux and Python 3.11 or newer. Windows needs a `python3` command and has not been tested yet.

## What you can ask
| Question | Tool behind it |
|---|---|
| How did my latest videos do? | `overview` |
| Where do viewers leave this video? | `retention_curve` |
| Which launch was stronger, day for day? | `compare_launches` |
| How did the first two weeks go? | `daily_stats` |
| Everything about one video | `video_report` |

Several channels work side by side, each with a nickname.

## Good to know
- **The sign-in runs out after 7 days** while your Google app is in test mode. Say "reconnect my channel": a few clicks.
- Watch time and retention arrive two to three days late. View counts are current.
- "Stayed to watch" exists only in YouTube Studio. Channel Analyst never guesses it.

## Remove it
Say "disconnect my channel from Channel Analyst", uninstall the plugin and delete `~/.channel-analyst`. Withdraw Google's permission at https://myaccount.google.com/connections.

## For developers
`plugins/channel-analyst/server/launch.py` starts everything and needs only Python itself. Tests: `~/.channel-analyst/venv/bin/python -m unittest discover plugins/channel-analyst/tests`. The package carries both formats: `.claude-plugin/` with `.mcp.json` for Claude Code, `plugin.json` with `mcp.json` for Codex.

MIT licence. Uses YouTube API Services; not made or endorsed by YouTube or Google.
