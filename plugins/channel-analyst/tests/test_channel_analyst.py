import asyncio
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

SERVER = Path(__file__).resolve().parents[1] / "server"
sys.path.insert(0, str(SERVER))
os.environ["CHANNEL_ANALYST_HOME"] = tempfile.mkdtemp()
import analyst  # noqa: E402
from google.auth.exceptions import RefreshError  # noqa: E402
from mcp import ClientSession, StdioServerParameters  # noqa: E402
from mcp.client.stdio import stdio_client  # noqa: E402
from sample import demo_channel, demo_get  # noqa: E402
from youtube import DATA, REPORTS, YouTube, duration_seconds, published  # noqa: E402

ONE, TWO = "demoClip001", "demoClip002"


class Store(dict):
    """A password store in memory."""
    def get_password(self, service, name): return self.get((service, name))
    def set_password(self, service, name, value): self[(service, name)] = value
    def delete_password(self, service, name): del self[(service, name)]


class Numbers(unittest.TestCase):
    def setUp(self):
        self.api = demo_channel()

    def test_pages(self):
        a = self.api.uploads(1, "")
        b = self.api.uploads(2, a["nextPageToken"])
        self.assertEqual([v["videoId"] for v in b["videos"]][0], TWO)
        self.assertIsNone(b["nextPageToken"])

    def test_only_the_own_channel(self):
        other = YouTube(demo_get, "another-channel")
        for call in (lambda: other.report(ONE), other.channel, lambda: self.api.report("x;video==12345678901")):
            with self.assertRaises(ValueError):
                call()

    def test_dates_and_seconds(self):
        self.assertEqual(str(published({"publishedAt": "2026-06-02T01:00:00Z"})), "2026-06-01")
        self.assertEqual(duration_seconds("PT1H1M4S"), 3664)

    def test_overview(self):
        rows = self.api.overview(3)["videos"]
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["analytics"]["averageViewPercentage"], 82)
        w = rows[0]["watchRatio"]
        self.assertGreater(w["at1s"], w["at3s"])
        self.assertGreater(w["at3s"], w["atEnd"])

    def test_overview_without_analytics(self):
        self.api.get = lambda url, **p: {} if url == REPORTS else demo_get(url, **p)
        self.assertIn("not ready", self.api.overview(1)["videos"][0]["analytics"])

    def test_open_and_missing_windows(self):
        self.assertEqual(self.api.compare([ONE, TWO], 15)["videos"][0]["status"], "window still open")
        self.api.get = lambda url, **p: {} if url == REPORTS else demo_get(url, **p)
        self.assertIn("incomplete", self.api.compare([ONE, TWO], 7)["videos"][0]["status"])

    def test_studio_values(self):
        with tempfile.TemporaryDirectory() as d:
            self.api.studio = Path(d) / "s.csv"
            self.api.studio.write_text(f"video_id,start,end,stayed_percent\n{ONE},2026-06-15,2026-06-21,71.8%\n")
            self.assertEqual(self.api.report(ONE)["studio"][0]["stayedToWatchPercent"], 71.8)


class SignIn(unittest.TestCase):
    def run_connect(self, expect, store, title="Fictional demo channel"):
        client = Path(tempfile.mkdtemp()) / "c.json"
        client.write_text(json.dumps({"installed": {"client_id": "id", "client_secret": "very-secret"}}))
        creds = Mock(refresh_token="token-from-google", granted_scopes=analyst.SCOPES)
        with patch.object(analyst, "check_store"), patch.object(analyst, "keyring", store), patch.object(analyst.InstalledAppFlow, "run_local_server", return_value=creds), \
                patch.object(analyst, "transport", return_value=demo_get), patch("builtins.print") as out:
            try:
                analyst.connect("main", str(client), expect)
            finally:
                self.printed = " ".join(str(c) for c in out.call_args_list)

    def test_saves_the_right_channel_only(self):
        store = Store()
        with self.assertRaisesRegex(ValueError, "Not saved"):
            self.run_connect("Another channel", store)
        self.assertEqual((store, analyst.channels()), ({}, {}))
        self.run_connect("fictional DEMO-channel", store)
        self.assertEqual(analyst.channels(), {"main": "Fictional demo channel"})
        self.assertNotIn("secret", self.printed)
        self.assertNotIn("token-from", self.printed)
        self.assertNotIn("token-from", (analyst.HOME / "channels.json").read_text())
        with patch.object(analyst, "check_store"), patch.object(analyst, "keyring", store), patch("builtins.print"):
            self.assertEqual(analyst.find_client("main", None)["client_id"], "id")      # a renewal needs no file
            analyst.forget("main")
        self.assertEqual((store, analyst.channels()), ({}, {}))

    def test_never_without_a_yes(self):
        with patch.object(sys.stdin, "isatty", return_value=False), self.assertRaisesRegex(ValueError, "--expect"):
            self.run_connect(None, Store())

    def test_wrong_client_type_and_nickname(self):
        f = Path(tempfile.mkdtemp()) / "c.json"
        f.write_text('{"web": {}}')
        with self.assertRaisesRegex(ValueError, "Desktop app"):
            analyst.find_client("main", str(f))
        for bad in ("demo", "Main", "../x", ""):
            with self.assertRaises(ValueError):
                analyst.check_nickname(bad)

    def test_google_answers(self):
        with patch.object(analyst, "AuthorizedSession") as session:
            get = analyst.transport(Mock(), "main")
            with self.assertRaises(ValueError):
                get("https://example.org")
            session.return_value.get.return_value.status_code = 403
            with self.assertRaisesRegex(RuntimeError, "both YouTube APIs"):
                get(REPORTS)
            self.assertFalse(session.return_value.get.call_args.kwargs["allow_redirects"])
            session.return_value.get.side_effect = RefreshError("details with a token")
            with self.assertRaisesRegex(RuntimeError, "'main' has run out") as e:
                get(DATA + "channels")
            self.assertNotIn("token", str(e.exception))


class Tools(unittest.IsolatedAsyncioTestCase):
    async def talk(self, command, args, home):
        env = {**os.environ, "CHANNEL_ANALYST_HOME": home}
        async with stdio_client(StdioServerParameters(command=command, args=args, env=env)) as (r, w):
            async with ClientSession(r, w) as c:
                hello = await c.initialize()
                tools = (await c.list_tools()).tools
                out = {}
                for t in tools:
                    self.assertTrue(t.annotations.readOnlyHint, t.name)
                    a = {"connections": {}, "setup_status": {}, "overview": {"channel": "demo"}, "list_videos": {"channel": "demo"},
                         "compare_launches": {"video_ids": [ONE, TWO], "channel": "demo"}}.get(t.name, {"video_id": ONE, "channel": "demo"})
                    x = await c.call_tool(t.name, a)
                    self.assertFalse(x.isError, x.content)
                    out[t.name] = str(x.content)
                if "overview" in out:
                    x = await c.call_tool("overview", {})
                    self.assertTrue(x.isError and "No channel is connected" in str(x.content))
                return hello, out

    async def test_server(self):
        _, out = await self.talk(sys.executable, [str(SERVER / "analyst.py"), "serve"], tempfile.mkdtemp())
        self.assertEqual(set(out), {"connections", "overview", "list_videos", "video_report", "daily_stats", "retention_curve", "compare_launches"})
        self.assertIn("FICTIONAL DEMO", out["overview"])

    async def test_before_setup(self):
        hello, out = await self.talk("python3", [str(SERVER / "launch.py"), "serve"], tempfile.mkdtemp())
        self.assertIn("not set up", hello.instructions)
        self.assertEqual(list(out), ["setup_status"])


class Package(unittest.TestCase):
    def test_both_formats_agree(self):
        root = SERVER.parent
        a, b = (json.loads((root / f).read_text()) for f in (".claude-plugin/plugin.json", "plugin.json"))
        for k in ("name", "version", "description", "license"):
            self.assertEqual(a[k], b[k], k)


if __name__ == "__main__":
    unittest.main()
