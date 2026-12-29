---
name: setup
description: Set up Channel Analyst, connect or reconnect a YouTube channel, or remove one. Use when the user wants to connect their channel, when a Channel Analyst tool says it is not set up, not connected or the sign-in has run out, and right after installing the plugin.
---

# Set up Channel Analyst

You do the technical part; the user only clicks in Google. Use plain words, one step at a time, and wait for the user where it says so.

**The program:** `${CLAUDE_PLUGIN_ROOT}/server/launch.py`, called with `python3` and the path in quotes. If the line above still shows a dollar sign, the program is `../../server/launch.py` seen from the folder of this file. Below it is called LAUNCH.

## 1. Install (once)
Run `python3 LAUNCH setup`. It downloads about 100 MB into `~/.channel-analyst`. If it asks for Python 3.11, send the user to python.org and stop.
Then run `python3 LAUNCH status`. A channel that already works needs nothing more. A sign-in that has run out: go straight to step 3.

To look around first, no Google needed: the tools accept `channel: "demo"` with fictional numbers.

## 2. The user's own Google client (once, free)
Google wants every user of a private tool to have their own client. Give the user these steps and wait for "done":
1. Create a project at https://console.cloud.google.com/projectcreate, signed in with the Google account that manages the channel.
2. In that project switch on https://console.cloud.google.com/apis/library/youtube.googleapis.com and https://console.cloud.google.com/apis/library/youtubeanalytics.googleapis.com
3. At https://console.cloud.google.com/auth/overview enter an app name (not containing "YouTube") and the email, choose **External**.
4. At https://console.cloud.google.com/auth/audience add the same email under **Test users**. Without this Google answers "Error 403: access_denied".
5. At https://console.cloud.google.com/auth/clients create a client of type **Desktop app** and download the JSON file. It stays in Downloads.

Never ask the user to paste that file, never open or print it.

## 3. Sign in
Ask for the exact name of the channel and choose a short nickname (lowercase, for example `main`). Tell the user that the browser opens now, that "Google hasn't verified this app" is normal for their own private app (**Continue**), and that both permissions must stay ticked. Then run in the background, it waits up to 4 minutes:

`python3 LAUNCH connect NICKNAME --expect "CHANNEL NAME"`

It saves the sign-in only when the chosen channel has that name. If the user cannot find the page, show the address the command printed.

## 4. Check
Run `python3 LAUNCH status`. If the Channel Analyst tools were not available before, ask the user to restart the app once. Then show the first result with `overview`.

## Good to know, tell the user
- While their Google app is in test mode the sign-in runs out after 7 days. Repeat step 3: a few clicks, no new file needed. "Publish app" would remove the limit, but Google then usually asks for a public home page and a privacy policy.
- The sign-in is kept in the computer's password store (macOS Keychain, Windows Credential Manager, Secret Service or KWallet). The JSON file can be deleted after connecting.
- Several channels: step 3 again with another nickname. Remove one: `python3 LAUNCH forget NICKNAME`.

| Message | Meaning |
|---|---|
| Error 403: access_denied | the email is missing under Test users |
| YouTube HTTP 403 | one of the two APIs is off in this project |
| not a "Desktop app" client | wrong client type, create a new one |
| Not saved: this is "..." | another channel was chosen, sign in again |
