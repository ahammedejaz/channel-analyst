#!/usr/bin/env python3
"""Starts Channel Analyst. Uses only what Python brings along, so it runs before anything is installed.

  launch.py serve                         the tool server (Claude Code and Codex start this themselves)
  launch.py setup                         installs the packages into ~/.channel-analyst (once, about 100 MB)
  launch.py status                        what is installed and connected
  launch.py connect NICKNAME --expect "Channel name" [--client FILE]     sign in with Google in the browser
  launch.py forget NICKNAME               removes the sign-in from this computer
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOME = Path(os.environ.get("CHANNEL_ANALYST_HOME") or Path.home() / ".channel-analyst")
ENV = HOME / "venv"
PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
STAMP = ENV / "installed.txt"
WANT = hashlib.sha256((HERE / "requirements.txt").read_bytes()).hexdigest()
SETUP = "Channel Analyst is installed but not set up yet. Run its setup skill (say: set up Channel Analyst), then restart this app."


def ready():
    return PYTHON.is_file() and STAMP.is_file() and STAMP.read_text() == WANT


def find_python():
    """A Python 3.11 or newer; the one that runs this file may be older (macOS ships 3.9)."""
    names = [sys.executable] + ["python3.%d" % n for n in range(14, 10, -1)] + ["python3", "python"]
    places = os.environ.get("PATH", "").split(os.pathsep) + ["/opt/homebrew/bin", "/usr/local/bin", str(Path.home() / ".local/bin")]
    for name in names:
        exe = name if os.path.isabs(name or "") else shutil.which(name, path=os.pathsep.join(places))
        if not exe:
            continue
        try:
            out = subprocess.run([exe, "-c", "import sys, venv, ensurepip; print(sys.version_info >= (3, 11))"], capture_output=True, text=True, timeout=20).stdout
        except (OSError, subprocess.SubprocessError):
            continue
        if out.strip() == "True":
            return exe
    return None


def setup():
    if ready():
        print("Already set up.")
        return
    HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    exe = find_python()
    if not exe:
        sys.exit("Channel Analyst needs Python 3.11 or newer. Get it from https://www.python.org/downloads/ and run setup again.")
    print("Installing into", ENV, flush=True)
    shutil.rmtree(ENV, ignore_errors=True)
    subprocess.run([exe, "-m", "venv", str(ENV)], check=True)
    subprocess.run([str(PYTHON), "-m", "pip", "install", "--disable-pip-version-check", "--no-cache-dir", "-q", "-r", str(HERE / "requirements.txt")], check=True)
    STAMP.write_text(WANT)
    print("Installed. Next: connect a channel.")


def wait_for_setup():
    """A very small tool server for the time before setup: it says what to do instead of failing silently."""
    tool = {"name": "setup_status", "description": "Channel Analyst is not set up yet. Call this to learn what to do.",
            "inputSchema": {"type": "object", "properties": {}}, "annotations": {"readOnlyHint": True}}
    for line in sys.stdin:
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        if not isinstance(msg, dict) or "id" not in msg or "method" not in msg:
            continue
        what, answer = msg["method"], {}
        if what == "initialize":
            answer = {"result": {"protocolVersion": msg.get("params", {}).get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}},
                                 "serverInfo": {"name": "channel-analyst", "version": "setup"}, "instructions": SETUP}}
        elif what == "tools/list":
            answer = {"result": {"tools": [tool]}}
        elif what == "tools/call":
            text = "Setup is finished. Restart this app (or reconnect the server) to use Channel Analyst." if ready() else SETUP
            answer = {"result": {"content": [{"type": "text", "text": text}]}}
        elif what == "ping":
            answer = {"result": {}}
        else:
            answer = {"error": {"code": -32601, "message": "Not available before setup"}}
        print(json.dumps({"jsonrpc": "2.0", "id": msg["id"], **answer}), flush=True)


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "setup":
        return setup()
    if what not in ("serve", "status", "connect", "forget", "check"):
        sys.exit(__doc__)
    if not ready():
        if what == "serve":
            return wait_for_setup()
        sys.exit("Run setup first: " + str(Path(__file__).resolve()) + " setup")
    args = [str(PYTHON), str(HERE / "analyst.py"), *sys.argv[1:]]
    if os.name == "nt":
        sys.exit(subprocess.run(args).returncode)
    os.execv(args[0], args)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit("The installation stopped (code %s). Check the internet connection and run setup again." % error.returncode)
    except KeyboardInterrupt:
        sys.exit(130)
