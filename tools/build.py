#!/usr/bin/env python3
"""Qatar Qurious site generator.

Reads episodes.json and regenerates, in place:
  - index.html: the road data + library cards (between QQ:EPISODES markers)
                and the JSON-LD block (between QQ:LD markers)
  - sitemap.xml (lastmod = today, Qatar time; one video entry per episode)
  - llms.txt

Run from the repo root:  python3 tools/build.py
Only episodes.json (and thumbs/epN.jpg, if available) should be edited by hand.
Optional per-episode field "road_rank" (integer) puts an episode earlier on the homepage road.
"""
import json, re, html, os, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://qatarqurious.com"
E = html.escape
QA = datetime.timezone(datetime.timedelta(hours=3))

data = json.load(open(os.path.join(ROOT, "episodes.json"), encoding="utf-8"))
EPS, COMING = data["episodes"], data["coming"]
REQUIRED = ["n", "id", "title", "youtube_title", "youtube_id", "date", "published",
            "summary", "transcript", "tradeoff", "sources", "checked"]
for e in EPS:
    missing = [k for k in REQUIRED if not e.get(k)]
    if missing:
        raise SystemExit(f"{e.get('n','?')}: missing {missing}")
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", e["youtube_id"]):
        raise SystemExit(f"{e['n']}: bad YouTube ID {e['youtube_id']!r}")


def thumb(e, absolute=False):
    """Own thumbnail if thumbs/<id>.jpg exists, else YouTube's."""
    if os.path.exists(os.path.join(ROOT, "thumbs", e["id"] + ".jpg")):
        return (SITE if absolute else "") + f"/thumbs/{e['id']}.jpg"
    return f"https://i.ytimg.com/vi/{e['youtube_id']}/hqdefault.jpg"


def replace_between(s, name, new):
    a, b = f"<!--QQ:{name}:START-->", f"<!--QQ:{name}:END-->"
    i, j = s.index(a) + len(a), s.index(b)
    return s[:i] + "\n" + new + "\n" + s[j:]


# ---------- road data (the drive) + library cards
# Road: up to 8 screens. If any episode has an integer "road_rank" in episodes.json, those lead (lowest first)
# and the rest are filled with the newest episodes; with no ranks, it is simply the newest 8 in release order.
ROAD_MAX = 8
ranked = sorted([e for e in EPS if isinstance(e.get("road_rank"), int)], key=lambda e: e["road_rank"])
rest = [e for e in EPS if e not in ranked]
road = (ranked + rest[::-1])[:ROAD_MAX] if ranked else EPS[-ROAD_MAX:]
road_json = json.dumps([{"n": e["n"], "title": e["title"], "yid": e["youtube_id"], "date": e["date"], "thumb": thumb(e)}
                        for e in road], ensure_ascii=False).replace("</", "<\\/")
cards = []
for e in reversed(EPS):
    yt = e["youtube_id"]
    tr = "".join(f"<p>{E(l)}</p>" for l in e["transcript"])
    src = "".join(f"<li>{E(x)}</li>" for x in e["sources"])
    cards.append(f'''<article class="ep" id="{e["id"]}">
  <button class="tb" type="button" data-yt="{yt}" data-t="{E(e["title"], quote=True)}" aria-label="Play: {E(e["title"], quote=True)}"><span class="fb"><b>{e["n"]}</b><i>{E(e["title"])}</i></span><img alt="{E(e["title"], quote=True)}, Qatar Qurious episode thumbnail" loading="lazy" src="{thumb(e)}"><span class="pl"></span></button>
  <p class="m">{e["n"]} · {E(e["date"].upper())}</p>
  <h3>{E(e["title"])}</h3>
  <p class="sum">{E(e["summary"])}</p>
  <details><summary>The catch, the sources and the transcript</summary>
    <p class="ct"><b>The catch.</b> {E(e["tradeoff"])}</p>
    <h4>Sources</h4><ul>{src}</ul>
    <p class="ck">Checked on {E(e["checked"])}</p>
    <h4>Transcript</h4><div class="tr">{tr}</div>
    <p class="wy"><a href="https://www.youtube.com/shorts/{yt}" rel="noopener">Watch on YouTube</a></p>
  </details>
</article>''')
episodes_html = '<script type="application/json" id="qq-eps">' + road_json + "</script>\n" + "\n".join(cards)

# ---------- JSON-LD: keep Organization/WebSite/Series, rebuild FAQ + videos
path = os.path.join(ROOT, "index.html")
s = open(path, encoding="utf-8").read()
# First run on a page without markers: wrap the two generated regions.
if "<!--QQ:LD:START-->" not in s:
    a = s.index('<script type="application/ld+json">'); b = s.index("</script>", a) + len("</script>")
    s = s[:a] + "<!--QQ:LD:START-->\n" + s[a:b] + "\n<!--QQ:LD:END-->" + s[b:]
old = re.search(r'<script type="application/ld\+json">\s*(.*?)\s*</script>', s, re.S).group(1)
keep = [n for n in json.loads(old)["@graph"] if n.get("@type") not in ("FAQPage", "VideoObject")]
faq = {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": e["youtube_title"], "acceptedAnswer": {
    "@type": "Answer", "text": e["summary"] + " Sources: " + "; ".join(e["sources"]) + ". Checked " + e["checked"] + "."}} for e in EPS]}
vids = []
for e in EPS:
    yt, thumbs = e["youtube_id"], [thumb(e, True)]
    if not thumbs[0].startswith("https://i.ytimg.com"):
        thumbs.append(f"https://i.ytimg.com/vi/{yt}/hqdefault.jpg")
    vids.append({"@type": "VideoObject", "name": e["youtube_title"], "description": e["summary"], "thumbnailUrl": thumbs,
                 "uploadDate": e["published"], "embedUrl": f"https://www.youtube.com/embed/{yt}",
                 "contentUrl": f"https://www.youtube.com/shorts/{yt}", "url": f"{SITE}/#{e['id']}", "inLanguage": "en",
                 "isPartOf": {"@type": "CreativeWorkSeries", "name": "How Everyday Qatar Works"},
                 "publisher": {"@id": SITE + "/#org"}, "transcript": " ".join(e["transcript"])})
ld = json.dumps({"@context": "https://schema.org", "@graph": keep + [faq] + vids}, ensure_ascii=False, indent=1)

s = replace_between(s, "LD", f'<script type="application/ld+json">\n{ld}\n</script>')
s = replace_between(s, "EPISODES", episodes_html)
open(path, "w", encoding="utf-8").write(s)

# ---------- sitemap.xml
today = datetime.datetime.now(QA).date().isoformat()
vxml = "".join(f"""
    <video:video>
      <video:thumbnail_loc>{thumb(e, True)}</video:thumbnail_loc>
      <video:title>{E(e['youtube_title'])}</video:title>
      <video:description>{E(e['summary'])}</video:description>
      <video:player_loc>https://www.youtube.com/embed/{e['youtube_id']}</video:player_loc>
      <video:publication_date>{e['published']}</video:publication_date>
    </video:video>""" for e in EPS)
open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8").write(f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:video="http://www.google.com/schemas/sitemap-video/1.1">
  <url>
    <loc>{SITE}/</loc>
    <lastmod>{today}</lastmod>{vxml}
  </url>
</urlset>
""")

# ---------- llms.txt
llms = f"""# Qatar Qurious

> Qatar Qurious is an educational brand of short, animated, source-backed explainers on how everyday Qatar works. Faceless animation, in English. Flagship series: How Everyday Qatar Works. Sign-off: "See everyday Qatar differently."

Every episode is built from a claim sheet: each sentence is tied to an official or credible source, the date it was checked, and a confidence level. Each episode also states the cost or limit of the system it explains. Illustrations are schematic, not plans or maps.

## Episodes
""" + "\n".join(f"- [{e['youtube_title']}](https://www.youtube.com/shorts/{e['youtube_id']}): {e['summary']} Sources: {'; '.join(e['sources'])}. Checked {e['checked']}." for e in EPS) + """

## Coming next
""" + "\n".join(f"- {c['title']} ({c['date']})" for c in COMING) + f"""

## Links
- [Website]({SITE}/)
- [YouTube Shorts](https://www.youtube.com/@QatarQurious/shorts)
- [Instagram](https://www.instagram.com/qatarqurious)
- [Facebook](https://www.facebook.com/qatarqurious)
- Contact: hello@qatarqurious.com

## Using our content
You may quote and summarise our episodes with attribution to Qatar Qurious and a link to the episode. For figures, cite the original sources listed for each episode.
"""
open(os.path.join(ROOT, "llms.txt"), "w", encoding="utf-8").write(llms)
print(f"built: {len(EPS)} episodes, {len(COMING)} coming, lastmod {today}")
