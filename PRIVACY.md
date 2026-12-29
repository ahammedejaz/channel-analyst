# Privacy

Channel Analyst runs on your own computer. Its makers run no server and receive nothing: no numbers, no sign-in, no usage data.

- **What it reads:** the name, uploads, counts and analytics of the YouTube channel you connect, through the YouTube Data API and the YouTube Analytics API, with two read-only permissions (`youtube.readonly`, `yt-analytics.readonly`).
- **Where the sign-in is kept:** in your computer's password store (macOS Keychain, Windows Credential Manager, Secret Service or KWallet). The names of connected channels are in `~/.channel-analyst/channels.json`.
- **What is stored:** no video numbers. They are fetched when you ask.
- **Who sees the answers:** the AI app you use (Claude Code or Codex) receives the numbers you ask for and handles them under its own terms.
- **Stop at any time:** `forget` removes the sign-in from your computer; https://myaccount.google.com/connections withdraws Google's permission. Then delete `~/.channel-analyst`.

This tool uses YouTube API Services. By using it you agree to the [YouTube Terms of Service](https://www.youtube.com/t/terms). See also the [Google Privacy Policy](https://policies.google.com/privacy). It is not made, endorsed or checked by YouTube or Google.
