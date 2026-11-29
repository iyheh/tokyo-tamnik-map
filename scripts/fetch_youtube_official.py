"""Official YouTube Data API v3 collector for a public playlist.

Uses only documented YouTube Data API v3 endpoints:
- https://www.googleapis.com/youtube/v3/playlistItems
- https://www.googleapis.com/youtube/v3/videos
- https://www.googleapis.com/youtube/v3/commentThreads

Expects YOUTUBE_API_KEY in the environment (never persisted to disk).
"""

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

API_BASE = "https://www.googleapis.com/youtube/v3"
PLAYLIST_ID = "PL0rnkkyLiIH-dt8Af3Fixb5gUCk0g3c58"
OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
OUT_PATH = os.path.join(OUT_DIR, "youtube_official.json")


def api_get(endpoint: str, params: dict, api_key: str, retries: int = 3) -> dict:
    q = {**params, "key": api_key}
    url = f"{API_BASE}/{endpoint}?{urllib.parse.urlencode(q)}"
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(url, timeout=20) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            # Comments disabled on a video -> non-fatal
            if e.code == 403 and "commentsDisabled" in body:
                return {"items": [], "_commentsDisabled": True}
            if e.code in (429, 500, 503) and attempt < retries - 1:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise RuntimeError(f"HTTP {e.code} on {endpoint}: {body[:300]}") from e
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(1.0 * (attempt + 1))
    return {}


def fetch_playlist_items(playlist_id: str, api_key: str) -> list[dict]:
    items = []
    page_token = None
    while True:
        params = {
            "part": "snippet,contentDetails",
            "playlistId": playlist_id,
            "maxResults": 50,
        }
        if page_token:
            params["pageToken"] = page_token
        data = api_get("playlistItems", params, api_key)
        for it in data.get("items", []):
            sn = it.get("snippet", {})
            vid = it.get("contentDetails", {}).get("videoId") or sn.get("resourceId", {}).get("videoId")
            if not vid:
                continue
            # Skip private/deleted placeholders
            if sn.get("title") in ("Private video", "Deleted video"):
                continue
            items.append({
                "position": sn.get("position", len(items)) + 1,
                "videoId": vid,
                "playlistTitle": sn.get("title", ""),
            })
        page_token = data.get("nextPageToken")
        if not page_token:
            break
    return items


def fetch_videos_details(video_ids: list[str], api_key: str) -> dict[str, dict]:
    details = {}
    for i in range(0, len(video_ids), 50):
        batch = video_ids[i : i + 50]
        data = api_get(
            "videos",
            {
                "part": "snippet,statistics,contentDetails",
                "id": ",".join(batch),
            },
            api_key,
        )
        for it in data.get("items", []):
            vid = it["id"]
            sn = it.get("snippet", {})
            st = it.get("statistics", {})
            cd = it.get("contentDetails", {})
            details[vid] = {
                "videoId": vid,
                "title": sn.get("title", ""),
                "localizedTitle": sn.get("localized", {}).get("title", ""),
                "description": sn.get("description", ""),
                "publishedAt": sn.get("publishedAt", ""),
                "channelTitle": sn.get("channelTitle", ""),
                "tags": sn.get("tags", []),
                "duration": cd.get("duration", ""),
                "viewCount": int(st.get("viewCount", 0) or 0),
                "likeCount": int(st.get("likeCount", 0) or 0),
                "commentCount": int(st.get("commentCount", 0) or 0),
                "thumbnail": (
                    sn.get("thumbnails", {}).get("high", {}).get("url")
                    or sn.get("thumbnails", {}).get("medium", {}).get("url")
                    or ""
                ),
            }
    return details


def fetch_top_comments(video_id: str, api_key: str, max_results: int = 30) -> list[dict]:
    data = api_get(
        "commentThreads",
        {
            "part": "snippet",
            "videoId": video_id,
            "order": "relevance",
            "maxResults": max_results,
            "textFormat": "plainText",
        },
        api_key,
    )
    out = []
    for it in data.get("items", []):
        top = it.get("snippet", {}).get("topLevelComment", {}).get("snippet", {})
        out.append({
            "author": top.get("authorDisplayName", ""),
            "authorChannelId": top.get("authorChannelId", {}).get("value", ""),
            "text": top.get("textDisplay", ""),
            "likeCount": int(top.get("likeCount", 0) or 0),
            "publishedAt": top.get("publishedAt", ""),
            "replyCount": int(it.get("snippet", {}).get("totalReplyCount", 0) or 0),
        })
    return out


def main():
    api_key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    if not api_key:
        print("ERROR: YOUTUBE_API_KEY environment variable is not set.", file=sys.stderr)
        sys.exit(1)

    os.makedirs(OUT_DIR, exist_ok=True)
    t0 = time.time()

    print(f"1/3 Fetching playlist items for {PLAYLIST_ID}...")
    pl_items = fetch_playlist_items(PLAYLIST_ID, api_key)
    print(f"    Found {len(pl_items)} public videos.")

    video_ids = [x["videoId"] for x in pl_items]
    print("2/3 Fetching video metadata & descriptions (batched 50/req)...")
    details_map = fetch_videos_details(video_ids, api_key)
    print(f"    Fetched metadata for {len(details_map)} videos.")

    print("3/3 Fetching top 50 relevance-sorted comments per video...")
    comments_map = {}
    errors = 0
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(fetch_top_comments, vid, api_key, 50): vid for vid in video_ids}
        done = 0
        for fut in as_completed(futs):
            vid = futs[fut]
            done += 1
            try:
                comments_map[vid] = fut.result()
            except Exception as e:
                errors += 1
                comments_map[vid] = []
                print(f"    WARN {vid}: {e}", file=sys.stderr)
            if done % 50 == 0 or done == len(video_ids):
                print(f"    Comments progress: {done}/{len(video_ids)} (errors={errors})", flush=True)

    records = []
    for item in pl_items:
        vid = item["videoId"]
        det = details_map.get(vid, {"videoId": vid, "title": item["playlistTitle"]})
        det["index"] = item["position"]
        det["comments"] = comments_map.get(vid, [])
        records.append(det)

    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(
            {
                "playlistId": PLAYLIST_ID,
                "fetchedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "videoCount": len(records),
                "videos": records,
            },
            f,
            ensure_ascii=False,
            indent=2,
        )

    print(f"DONE! Saved {len(records)} videos to {OUT_PATH} in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
