"""Deterministic, fictional API responses for an offline MCP demo."""
from datetime import date, timedelta
from youtube import DATA, REPORTS, YouTube

CHANNEL = "demo-channel"
CLIPS = {
    "demoClip001": ("Why trains use tapered wheels", 15, 120, 82),
    "demoClip002": ("The purpose of a runaway truck ramp", 10, 90, 66),
    "demoClip003": ("What those road reflectors do", 5, 75, 71),
}
TODAY = date(2026, 6, 30)


def demo_get(url, **params):
    if url == DATA+"channels":
        return {"items": [{"id": CHANNEL, "snippet": {"title": "Fictional demo channel"},
                           "contentDetails": {"relatedPlaylists": {"uploads": "demo-uploads"}}}]}
    if url == DATA+"playlistItems":
        start = int(params.get("pageToken", 0))
        end = start+params["maxResults"]
        return {"items": [{"contentDetails": {"videoId": vid}} for vid in list(CLIPS)[start:end]],
                "nextPageToken": str(end) if end < len(CLIPS) else None}
    if url == DATA+"videos":
        items = []
        for vid in params["id"].split(","):
            if vid not in CLIPS:
                continue
            title, day, views, _ = CLIPS[vid]
            n = 30-day
            items.append(dict(id=vid, snippet=dict(title=title, channelId=CHANNEL,
                              publishedAt=f"2026-06-{day:02d}T14:00:00Z"),
                              contentDetails={"duration": "PT25S"}, status={"privacyStatus": "public"},
                              statistics=dict(viewCount=str(n*views), likeCount=str(n*5),
                                              commentCount=str(n))))
        return {"items": items}
    assert url == REPORTS
    vid = params["filters"].split("==")[1]
    title, day, views, pct = CLIPS[vid]
    dims = params.get("dimensions", "")
    headers = ([*dims.split(",")] if dims else []) + params["metrics"].split(",")
    start = max(date(2026, 6, day), date.fromisoformat(params["startDate"]))
    end = min(TODAY-timedelta(days=1), date.fromisoformat(params["endDate"]))
    n = (end-start).days+1

    def stats(k):
        return [views*k, 60*k, int(k*pct/4), round(pct/4), pct, 5*k, k, k, k, 0]

    if n < 1:
        rows = []
    elif dims == "elapsedVideoTimeRatio":
        rows = [[i/100, round(1.15-i*(1.25-pct/100)/100, 3), 0.56] for i in range(1,101)]
    elif dims == "day,creatorContentType":
        rows = [[str(start+timedelta(days=i)), "SHORTS", *stats(1)] for i in range(n)]
    else:
        rows = [stats(n)]
    return {"columnHeaders": [{"name": h} for h in headers], "rows": rows}


def demo_channel():
    return YouTube(demo_get, CHANNEL, today=TODAY)
