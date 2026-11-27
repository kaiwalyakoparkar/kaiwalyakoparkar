"""Write my latest AI posts from gravitee.io/blog (no release posts) into README.md between markers.

gravitee.io has no RSS, so: public sitemap -> newest posts -> read each page's embedded metadata.
"""
import json, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor

SITEMAP = "https://www.gravitee.io/sitemap.gravitee.xml"
README = sys.argv[1] if len(sys.argv) > 1 else "README.md"
START, END = "<!-- GRAVITEE-AI:START -->", "<!-- GRAVITEE-AI:END -->"
KEEP = 5
AUTHOR = "Kaiwalya Koparkar"

AI = re.compile(r"\b(ai|agents?|agentic|llms?|mcps?|a2a|genai|models?|inference|rag|openai|claude|gpt|guardrails?)\b", re.I)
RELEASE = re.compile(r"\b(release|what'?s new|gravitee \d+\.\d+|apim \d|am \d)\b", re.I)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (profile-readme-bot)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def meta(url):
    try:
        m = re.search(r"const currentPage = (\{.*?\});", get(url), re.S)
        d = json.loads(m.group(1))
        a = d.get("author")
        name = a.get("name", "") if isinstance(a, dict) else ""
        return {"url": url, "title": d["title"].strip(), "date": d.get("publishedAt") or "", "author": name}
    except Exception as e:  # one broken page must not kill the run
        print(f"skip {url}: {e}", file=sys.stderr)
        return None


xml = get(SITEMAP)
urls = re.findall(r"<loc>(https://www\.gravitee\.io/blog/(?!tag/)[^<]+)</loc><lastmod>([^<]+)</lastmod>", xml)
urls = [u for u, _ in urls]  # ponytail: full scan (~500 pages, ~1 min); fine for a 6h cron

with ThreadPoolExecutor(12) as ex:
    posts = [p for p in ex.map(meta, urls) if p and p["author"] == AUTHOR]

slug = lambda p: p["url"].rsplit("/", 1)[-1].replace("-", " ")
picked = [p for p in posts
          if AI.search(p["title"] + " " + slug(p)) and not RELEASE.search(p["title"] + " " + slug(p))]
picked = sorted(picked, key=lambda p: p["date"], reverse=True)[:KEEP]
assert picked, "no AI posts by author found; refusing to blank the README section"

block = "\n".join(f"- [{p['title']}]({p['url']})" for p in picked)
readme = open(README, encoding="utf-8").read()
new = re.sub(re.escape(START) + r".*?" + re.escape(END), f"{START}\n{block}\n{END}", readme, flags=re.S)
assert new != readme or block in readme, "markers missing in README"
open(README, "w", encoding="utf-8").write(new)
print(block)
