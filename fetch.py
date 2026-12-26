"""Pulls Lagos jobs from the Jooble API and merges them into site/jobs.json."""
import json, os, re, sys, time, urllib.request
from datetime import datetime, timedelta, timezone
from html import unescape
from pathlib import Path

KEY = os.environ.get("JOOBLE_KEY", "").strip()
LOCATION = "Lagos"
SEARCHES = ["graduate trainee", "admin officer", "customer service",
            "teacher", "human resources", "content writer"]
KEEP_DAYS = 30
STORE = Path("site/jobs.json")

def clean(text):
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", str(text or ""))).split())

def search(words):
    body = json.dumps({"keywords": words, "location": LOCATION}).encode()
    req = urllib.request.Request(
        f"https://ng.jooble.org/api/{KEY}", data=body,
        headers={"Content-Type": "application/json", "User-Agent": "lagos-jobs/1.0"})
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res).get("jobs", [])

def main():
    if not KEY:
        sys.exit("JOOBLE_KEY secret is missing")
    now = datetime.now(timezone.utc)
    old = json.loads(STORE.read_text())["jobs"] if STORE.exists() else []
    jobs = {j["link"]: j for j in old}
    worked = 0
    for words in SEARCHES:
        try:
            found = search(words)
            worked += 1
        except Exception as err:
            # Never print the URL: it contains the key.
            print(f"{words}: failed ({type(err).__name__} {getattr(err, 'code', '')})")
            continue
        print(f"{words}: {len(found)} results")
        for item in found:
            link = item.get("link", "")
            if not link.startswith("http"):
                continue
            first_seen = jobs.get(link, {}).get("first_seen", now.isoformat())
            jobs[link] = {
                "link": link, "title": clean(item.get("title")),
                "company": clean(item.get("company")),
                "place": clean(item.get("location")),
                "salary": clean(item.get("salary")),
                "summary": clean(item.get("snippet"))[:220],
                "source": clean(item.get("source")), "search": words,
                "first_seen": first_seen, "last_seen": now.isoformat()}
        time.sleep(1)
    if not worked:
        sys.exit("Every search failed. Check the API key and its request limit.")
    cutoff = (now - timedelta(days=KEEP_DAYS)).isoformat()
    kept = sorted((j for j in jobs.values() if j["last_seen"] >= cutoff),
                  key=lambda j: j["first_seen"], reverse=True)
    STORE.parent.mkdir(exist_ok=True)
    STORE.write_text(json.dumps({"updated": now.isoformat(), "jobs": kept}, indent=1))
    print(f"Saved {len(kept)} jobs")

if __name__ == "__main__":
    main()
