"""YouTube Data API v3 reader: video metadata + top comments.

Key: either saved as a network secret for www.googleapis.com
(header X-goog-api-key, injected by the session proxy), or read from the
YOUTUBE_API_KEY (or GOOGLE_API_KEY) environment variable. The key is never written to disk.

usage: python3 -I yt_api.py OUTDIR VIDEO_ID [VIDEO_ID ...]
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request

API = "https://www.googleapis.com/youtube/v3/"


def get(method, **params):
    key = os.environ.get("YOUTUBE_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if key:
        params = dict(params, key=key)
    url = API + method + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:400]
        return {"_error": e.code, "_body": body}


def main():
    out, ids = sys.argv[1], sys.argv[2:]
    os.makedirs(out, exist_ok=True)
    meta = get("videos", part="snippet,statistics,contentDetails", id=",".join(ids[:50]))
    with open(os.path.join(out, "videos.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    if "_error" in meta:
        print("videos.list error", meta["_error"], meta["_body"])
        return
    print("videos:", len(meta.get("items", [])))
    for vid in ids:
        comments, token, pages = [], None, 0
        while pages < 3:  # up to 300 top-level comments, 1 quota unit per page
            p = dict(part="snippet", videoId=vid, order="relevance",
                     maxResults=100, textFormat="plainText")
            if token:
                p["pageToken"] = token
            r = get("commentThreads", **p)
            pages += 1
            if "_error" in r:
                comments.append({"_error": r["_error"], "_body": r["_body"]})
                break
            for it in r.get("items", []):
                s = it["snippet"]["topLevelComment"]["snippet"]
                comments.append({
                    "likes": s.get("likeCount", 0),
                    "replies": it["snippet"].get("totalReplyCount", 0),
                    "date": s.get("publishedAt", "")[:10],
                    "text": s.get("textDisplay", ""),
                })
            token = r.get("nextPageToken")
            if not token:
                break
            time.sleep(0.3)
        with open(os.path.join(out, f"c_{vid}.json"), "w", encoding="utf-8") as f:
            json.dump(comments, f, ensure_ascii=False, indent=1)
        print(vid, "comments:", len(comments))


if __name__ == "__main__":
    main()
