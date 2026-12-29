"""YouTube Data and Analytics queries. Read-only. The tools can not pass web addresses or file names."""
import csv
import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
DATA = "https://youtube.googleapis.com/youtube/v3/"
REPORTS = "https://youtubeanalytics.googleapis.com/v2/reports"
METRICS = ("views,engagedViews,estimatedMinutesWatched,averageViewDuration,"
           "averageViewPercentage,likes,comments,shares,subscribersGained,subscribersLost")
NOTES = ("Dates use Pacific time. Analytics may lag or omit data. Missing values are unknown. "
         "Engaged views count plays, not unique people. Do not infer Studio's Stayed to watch "
         "percentage from engaged views divided by views.")


def check_id(value):
    if not re.fullmatch(r"[a-zA-Z0-9_-]{11}", value):
        raise ValueError("Use the 11-character video ID from list_videos.")


def published(video):
    return datetime.fromisoformat(video["publishedAt"]).astimezone(PT).date()


def video_record(item):
    stats = item.get("statistics", {})
    return dict(videoId=item["id"], title=item["snippet"]["title"],
                publishedAt=item["snippet"]["publishedAt"],
                duration=item["contentDetails"]["duration"],
                visibility=item["status"]["privacyStatus"],
                currentCounts={k: int(stats[k]) if k in stats else None
                               for k in ("viewCount", "likeCount", "commentCount")})


def duration_seconds(value):
    match = re.fullmatch(r"P(?:(\d+)D)?T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", value)
    if match:
        return sum(int(n or 0)*unit for n, unit in zip(match.groups(), (86400, 3600, 60, 1)))


def read_studio(path, vid):
    if path is None or not path.is_file():
        return []
    records = []
    try:
        with path.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                if row["video_id"].strip() != vid:
                    continue
                start, end = (date.fromisoformat(row[k].strip()) for k in ("start", "end"))
                pct = float(row["stayed_percent"].strip().rstrip("%"))
                if start > end or not 0 <= pct <= 100:
                    raise ValueError
                records.append(dict(source="Manual YouTube Studio entry", start=str(start),
                                    end=str(end), stayedToWatchPercent=pct))
    except (KeyError, AttributeError, ValueError, csv.Error, OSError):
        return [{"warning": "Check the Studio CSV headers, dates and percentage."}]
    return records[-10:]


class YouTube:
    def __init__(self, get, channel_id=None, studio=None, today=None):
        self.get = get
        self.channel_id = channel_id
        self.studio = studio
        self.today = today or datetime.now(PT).date()

    def channel(self):
        result = self.get(DATA+"channels", part="snippet,contentDetails", mine="true")
        items = result.get("items", [])
        if len(items) != 1:
            raise ValueError("Sign in again and select a single YouTube channel.")
        item = items[0]
        if self.channel_id and item["id"] != self.channel_id:
            raise ValueError("This sign-in now belongs to another channel. Connect the channel again.")
        self.channel_id = item["id"]
        return {"channelId": item["id"], "title": item["snippet"]["title"],
                "uploads": item["contentDetails"]["relatedPlaylists"]["uploads"]}

    def videos(self, ids):
        if not ids:
            return {}
        for vid in ids:
            check_id(vid)
        result = self.get(DATA+"videos", part="snippet,contentDetails,status,statistics",
                          id=",".join(ids))
        return {v["id"]: video_record(v) for v in result.get("items", [])
                if v["snippet"]["channelId"] == self.channel_id and v["id"] in ids}

    def video(self, vid):
        value = self.videos([vid]).get(vid)
        if not value:
            raise ValueError("Video unavailable on this connected channel.")
        if published(value) > self.today:
            raise ValueError("Publication is in the future.")
        return value

    def uploads(self, limit, token):
        if not 1 <= limit <= 50:
            raise ValueError("Choose a limit from 1 to 50.")
        opts = {"pageToken": token} if token else {}
        data = self.get(DATA+"playlistItems", playlistId=self.channel()["uploads"],
                        part="contentDetails", maxResults=limit, **opts)
        ids = [v["contentDetails"]["videoId"] for v in data.get("items", [])]
        found = self.videos(ids)
        return {"videos": [found[i] for i in ids if i in found],
                "unavailableCount": sum(i not in found for i in ids),
                "nextPageToken": data.get("nextPageToken")}

    def query(self, vid, start, end, dimensions="", metrics=METRICS):
        check_id(vid)
        args = dict(ids="channel==MINE", filters="video=="+vid, metrics=metrics,
                    startDate=str(start), endDate=str(end))
        if dimensions:
            args["dimensions"] = dimensions
        result = self.get(REPORTS, **args)
        keys = [h["name"] for h in result.get("columnHeaders", [])]
        return [dict(zip(keys, row, strict=True)) for row in result.get("rows", [])]

    def report(self, vid):
        video = self.video(vid)
        start = published(video)
        rows = self.query(vid, start, self.today)
        return dict(video=video, requestedStart=str(start), requestedEnd=str(self.today),
                    analytics=rows[0] if rows else None, studio=read_studio(self.studio, vid),
                    notes=NOTES+" Current counts and period activity can differ.")

    def daily(self, vid, offset, days):
        if offset < 0 or not 1 <= days <= 90:
            raise ValueError("Use offset >= 0 and 1 to 90 days.")
        pub = published(self.video(vid))
        if offset > (self.today-pub).days:
            raise ValueError("Requested window is in the future.")
        start = pub + timedelta(days=offset)
        end = min(self.today, start+timedelta(days=days-1))
        rows = self.query(vid, start, end, "day,creatorContentType")
        return dict(videoId=vid, start=str(start), requestedEnd=str(end),
                    rows=sorted(rows, key=lambda r: r["day"]),
                    nextOffset=offset+days if end < self.today else None, notes=NOTES)

    def retention(self, vid):
        video = self.video(vid)
        total = duration_seconds(video["duration"])
        rows = self.query(vid, published(video), self.today, "elapsedVideoTimeRatio",
                          "audienceWatchRatio,relativeRetentionPerformance")
        rows.sort(key=lambda r: r["elapsedVideoTimeRatio"])
        if total:
            for r in rows:
                r["approxSeconds"] = round(total * r["elapsedVideoTimeRatio"], 2)
        return dict(videoId=vid, duration=video["duration"], points=rows,
                    notes="Since publication. Replays can put watch ratio above 1. "
                          "Empty means unavailable. This curve does not measure swipe-away rate.")

    def overview(self, limit, token=""):
        """Latest public uploads with their key numbers in one table."""
        if not 1 <= limit <= 15:
            raise ValueError("Choose a limit from 1 to 15.")
        page, rows = self.uploads(limit, token), []
        for video in page["videos"]:
            row = dict(videoId=video["videoId"], title=video["title"], publishedAt=video["publishedAt"], seconds=duration_seconds(video["duration"]),
                       visibility=video["visibility"], **video["currentCounts"])
            rows.append(row)
            if video["visibility"] != "public" or published(video) > self.today:
                continue
            total = self.query(video["videoId"], published(video), self.today)
            if not total:
                row["analytics"] = "not ready yet (often two to three days after publishing)"
                continue
            row["analytics"] = {k: total[0][k] for k in ("views", "engagedViews", "averageViewDuration", "averageViewPercentage", "subscribersGained")}
            curve = sorted(self.query(video["videoId"], published(video), self.today, "elapsedVideoTimeRatio", "audienceWatchRatio,relativeRetentionPerformance"), key=lambda r: r["elapsedVideoTimeRatio"])
            if curve and row["seconds"]:
                at = lambda s: next((round(r["audienceWatchRatio"], 3) for r in curve if r["elapsedVideoTimeRatio"] * row["seconds"] >= s), None)
                row["watchRatio"] = {"at1s": at(1), "at3s": at(3), "atHalf": at(row["seconds"] / 2), "atEnd": round(curve[-1]["audienceWatchRatio"], 3)}
        return dict(videos=rows, nextPageToken=page["nextPageToken"], notes=NOTES + " Watch ratios count replays and can be above 1: compare videos with each other.")

    def compare(self, ids, days):
        if not 2 <= len(ids) <= 10 or len(set(ids)) != len(ids) or not 1 <= days <= 28:
            raise ValueError("Use 2 to 10 distinct video IDs and 1 to 28 days.")
        found = self.videos(ids)
        results = []
        for vid in ids:
            out = {"videoId": vid}
            results.append(out)
            if vid not in found:
                out["status"] = "unavailable"
                continue
            video = found[vid]
            start = published(video)+timedelta(days=1)
            end = start+timedelta(days=days-1)
            out.update(title=video["title"], duration=video["duration"], start=str(start), end=str(end))
            if end >= self.today:
                out["status"] = "window still open"
                continue
            rows = self.query(vid, start, end, "day,creatorContentType")
            out["contentTypes"] = sorted({r["creatorContentType"] for r in rows})
            out["daysReported"] = len({r["day"] for r in rows})
            if out["daysReported"] != days:
                out["status"] = "incomplete or suppressed"
                continue
            summary = self.query(vid, start, end)
            out["analytics"] = summary[0] if summary else None
            out["status"] = "reported" if summary else "no aggregate"
        return {"firstFullPacificDays": days, "videos": results,
                "notes": "Excludes publication day. Compare only reported rows of like format "
                         "and duration. These are calendar days, not rolling 24-hour windows. "+NOTES}
