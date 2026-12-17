"""Transcribe a public YouTube video with the Gemini API (official YouTube URL input).

Google fetches the video on its side; nothing is downloaded here.
The output is model-generated: treat it as a draft transcript, not as
YouTube's own captions.

Key: either a network secret for generativelanguage.googleapis.com
(header x-goog-api-key, injected by the session proxy), or the
GEMINI_API_KEY / GOOGLE_API_KEY environment variable. Never written to disk.

usage:
  python3 -I gemini_transkript.py --models            # list available models
  python3 -I gemini_transkript.py OUTDIR VIDEO_ID [VIDEO_ID ...] [--model NAME]
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://generativelanguage.googleapis.com/v1beta/"
PROMPT = (
    "Transcribe the spoken audio of this video verbatim, in its original language. "
    "Do not summarize, translate, correct or add anything. "
    "Start each paragraph with a [mm:ss] timestamp. "
    "Mark inaudible parts as [unclear] and music-only stretches as [music]. "
    "After the transcript, on a line starting with 'ON-SCREEN:', list any on-screen "
    "text that is not spoken (e.g. settings, numbers, labels), with timestamps."
)


def call(path, body=None):
    params = {}
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if key:
        params["key"] = key
    url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        return {"_error": e.code, "_body": e.read().decode("utf-8", "replace")[:600]}


def list_models():
    r = call("models")
    if "_error" in r:
        print("error", r["_error"], r["_body"])
        return
    for m in r.get("models", []):
        if "generateContent" in m.get("supportedGenerationMethods", []):
            print(m["name"].split("/", 1)[1], "-", m.get("displayName", ""))


def transcribe(vid, model):
    body = {
        "contents": [{"parts": [
            {"file_data": {"file_uri": f"https://www.youtube.com/watch?v={vid}"}},
            {"text": PROMPT},
        ]}],
        "generationConfig": {"temperature": 0},
    }
    return call(f"models/{model}:generateContent", body)


def main():
    args = sys.argv[1:]
    if args[:1] == ["--models"]:
        list_models()
        return
    model = "gemini-2.5-flash"
    if "--model" in args:
        i = args.index("--model")
        model = args[i + 1]
        del args[i:i + 2]
    out, ids = args[0], args[1:]
    os.makedirs(out, exist_ok=True)
    for vid in ids:
        r = transcribe(vid, model)
        if "_error" in r:
            print(vid, "error", r["_error"], r["_body"])
            if r["_error"] == 404:
                print("model not found; run with --models")
                return
            continue
        cand = (r.get("candidates") or [{}])[0]
        text = "".join(p.get("text", "") for p in cand.get("content", {}).get("parts", []))
        with open(os.path.join(out, f"t_{vid}.txt"), "w", encoding="utf-8") as f:
            f.write(f"# video {vid} | model {model} | finish {cand.get('finishReason')}\n")
            f.write(f"# usage {json.dumps(r.get('usageMetadata', {}))}\n\n")
            f.write(text)
        print(vid, "chars:", len(text), "finish:", cand.get("finishReason"))
        time.sleep(2)


if __name__ == "__main__":
    main()
