#!/usr/bin/env python3
"""Qatar Qurious site generator.

Reads episodes.json and regenerates, in place:
  - index.html: the episode list + panels (between QQ:EPISODES markers)
                and the JSON-LD block (between QQ:LD markers)
  - sitemap.xml (lastmod = today, Qatar time; one video entry per episode)
  - llms.txt

Run from the repo root:  python3 tools/build.py
Only episodes.json (and thumbs/epN.jpg, if available) should be edited by hand.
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


# ---------- episode list + panels
lst, panels = [], []
for i, e in enumerate(EPS):
    yt, sel = e["youtube_id"], "true" if i == 0 else "false"
    lst.append(f'<button class="ep-btn" role="tab" id="tab-{e["id"]}" aria-controls="{e["id"]}" aria-selected="{sel}">'
               f'<span class="n">{e["n"]} · {e["date"]}</span><span class="t">{E(e["title"])}</span></button>')
    tr = "".join(f"<p>{E(l)}</p>" for l in e["transcript"])
    src = "".join(f"<li>{E(x)}</li>" for x in e["sources"])
    t = thumb(e)
    img = (f'<img src="{t}" width="540" height="960"' if t.startswith("/") else
           f'<img src="{t}"') + f' alt="{E(e["title"])}, Qatar Qurious episode thumbnail" loading="lazy">'
    panels.append(f'''<article class="ep-panel" id="{e["id"]}" role="tabpanel" aria-labelledby="tab-{e["id"]}"{'' if i == 0 else ' hidden'}>
  <div class="media"><div class="player"><a class="poster" href="https://www.youtube.com/shorts/{yt}" rel="noopener" data-yt="{yt}" aria-label="Play {E(e["title"])}">{img}<span class="play">▶ Play</span></a></div>
    <a class="sub" href="https://www.youtube.com/@QatarQurious?sub_confirmation=1" rel="noopener" target="_blank">Subscribe on YouTube</a></div>
  <div class="ep-meta">
    <h3>{E(e["title"])}</h3>
    <div class="date">{e["n"]} · Released {e["date"]}</div>
    <p class="sum">{E(e["summary"])}</p>
    <div class="tabs" role="tablist"><button class="tab" data-t="transcript" aria-selected="true">Transcript</button><button class="tab" data-t="sources" aria-selected="false">Sources</button><button class="tab" data-t="catch" aria-selected="false">The catch</button></div>
    <div class="pane transcript on" data-p="transcript">{tr}</div>
    <div class="pane" data-p="sources"><div class="receipt"><div class="hd"><span>QATAR QURIOUS</span><span>{e["n"]}</span></div><ul>{src}</ul><div class="ft"><span>Illustrations schematic</span><span class="stamp">CHECKED {e["checked"].upper()}</span></div></div>
      <p class="srcnote">Full source links are in the <a href="https://www.youtube.com/shorts/{yt}" rel="noopener">YouTube description</a>. Spot an error? <a href="#" data-mail="correction">Tell us</a>.</p></div>
    <div class="pane" data-p="catch"><div class="tradeoff"><b>The trade-off.</b> {E(e["tradeoff"])}</div></div>
  </div>
</article>''')
for c in COMING:
    lst.append(f'<div class="ep-btn soon" aria-disabled="true"><span class="n">{c["n"]} · {c["date"]}</span><span class="t">Coming: {E(c["title"])}</span></div>')
episodes_html = f'''<div class="ep-list" role="tablist" aria-label="Episodes" id="epList">
          {"".join(lst)}
        </div>
        <div class="ep-panels">
{"".join(panels)}
        </div>'''

# ---------- JSON-LD: keep Organization/WebSite/Series, rebuild FAQ + videos
path = os.path.join(ROOT, "index.html")
s = open(path, encoding="utf-8").read()
# First run on a page without markers: wrap the two generated regions.
if "<!--QQ:LD:START-->" not in s:
    a = s.index('<script type="application/ld+json">'); b = s.index("</script>", a) + len("</script>")
    s = s[:a] + "<!--QQ:LD:START-->\n" + s[a:b] + "\n<!--QQ:LD:END-->" + s[b:]
if "<!--QQ:EPISODES:START-->" not in s:
    a = s.index('<div class="ep-list" role="tablist"')
    b = s.index("</article>\n        </div>", a) + len("</article>\n        </div>")
    s = s[:a] + "<!--QQ:EPISODES:START-->\n" + s[a:b] + "\n<!--QQ:EPISODES:END-->" + s[b:]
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

> Qatar Qurious is an educational brand of short, animated, source-backed explainers on how everyday Qatar works. Faceless animation, in English, new episodes every Tuesday and Friday. Flagship series: How Everyday Qatar Works. Sign-off: "See everyday Qatar differently."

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
