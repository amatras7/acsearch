import hashlib
import json
import os
import time
import uuid
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

OUTPUT = Path(__file__).resolve().parents[1] / "site" / "papers.json"
PREVIOUS = "https://amatras7.github.io/acsearch/papers.json"


def translate(title, key, secret):
    salt = uuid.uuid4().hex
    now = str(int(time.time()))
    short = title if len(title) <= 20 else title[:10] + str(len(title)) + title[-10:]
    sign = hashlib.sha256((key + short + salt + now + secret).encode()).hexdigest()
    payload = urlencode(dict(q=title, appKey=key, salt=salt, curtime=now, sign=sign,
                             signType="v3", to="zh-CHS", **{"from": "en"})).encode()
    with urlopen("https://openapi.youdao.com/api", data=payload, timeout=15) as response:
        data = json.load(response)
    if str(data["errorCode"]) != "0":
        raise ValueError("Youdao error " + str(data["errorCode"]))
    return data["translation"][0]


def enrich(rows, previous, key, secret):
    past = {p.get("doi") or p.get("pmid") or p.get("link"): p for p in previous}
    available = {p["title"]: p["titleZh"] for p in previous if p.get("titleZh")}
    for p in rows:
        title = p["title"]
        old = past.get(p.get("doi") or p.get("pmid") or p.get("link"), {})
        if title in available:
            p["titleZh"] = available[title]
        elif key and secret and (title != old.get("title") or old.get("youdaoPending")):
            p["youdaoPending"] = True
    for p in rows:
        if not p.get("youdaoPending"):
            continue
        title = p["title"]
        try:
            if title not in available:
                available[title] = translate(title, key, secret)
                time.sleep(0.25)
            p["titleZh"] = available[title]
            del p["youdaoPending"]
        except (OSError, ValueError, KeyError, IndexError) as error:
            print("Translation paused:", type(error).__name__, str(error)[:100])
            break


def main():
    key, secret = os.getenv("YOUDAO_APP_KEY"), os.getenv("YOUDAO_APP_SECRET")
    if not (key and secret):
        print("Youdao credentials not configured; using browser translation.")
        return
    with urlopen(PREVIOUS + "?run=" + str(time.time_ns()), timeout=30) as response:
        previous = json.load(response)["papers"]
    if not previous:
        raise ValueError("Previous snapshot is empty")
    snapshot = json.loads(OUTPUT.read_bytes())
    enrich(snapshot["papers"], previous, key, secret)
    OUTPUT.write_text(json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")), encoding="utf8")


if __name__ == "__main__":
    main()
