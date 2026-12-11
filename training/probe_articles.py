"""Out-of-distribution probe: score current articles from real newsrooms.

The ISOT training set is all Reuters on the "real" side, so the only honest way
to know whether the model learned "news writing" or "Reuters" is to hand it
articles it has never seen from newsrooms that are not Reuters, and count how
often it calls them fake. Same idea for Arabic, where the model was trained on
short fact-check items and now has to face full articles.

    python training/probe_articles.py --lang en --per-outlet 8

Nothing here trains anything. It writes probe_<lang>.json.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.scorer import Model  # noqa: E402
from app import preprocess  # noqa: E402

UA = "Mozilla/5.0 (compatible; style-check-probe/1.0)"

FEEDS = {
    "en": [
        ("BBC News", "https://feeds.bbci.co.uk/news/world/rss.xml"),
        ("The Guardian", "https://www.theguardian.com/world/rss"),
        ("Al Jazeera English", "https://www.aljazeera.com/xml/rss/all.xml"),
        ("NPR", "https://feeds.npr.org/1001/rss.xml"),
        ("Sky News", "https://feeds.skynews.com/feeds/rss/world.xml"),
    ],
    "ar": [
        ("BBC Arabic", "https://feeds.bbci.co.uk/arabic/rss.xml"),
        ("Al Jazeera Arabic", "https://www.aljazeera.net/aljazeerarss/a7c186be-1baa-4bd4-9d80-a84db769f779/73d0e1b4-532f-45ef-b135-bfdff8b8cab9"),
        ("Sky News Arabia", "https://www.skynewsarabia.com/web/rss/95.xml"),
    ],
}

TAG_RE = re.compile(r"<[^>]+>")
PARA_RE = re.compile(r"<p[^>]*>(.*?)</p>", re.S | re.I)


def fetch(url: str, timeout: int = 20) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")


def rss_items(xml_text: str, limit: int):
    try:
        root = ET.fromstring(xml_text.encode("utf-8"))
    except ET.ParseError:
        return []
    out = []
    for item in root.iter():
        if item.tag.split("}")[-1] not in ("item", "entry"):
            continue
        link = ""
        for child in item:
            if child.tag.split("}")[-1] == "link":
                link = (child.text or "").strip() or child.attrib.get("href", "")
                if link:
                    break
        if link:
            out.append(link)
        if len(out) >= limit:
            break
    return out


def article_text(html: str) -> str:
    paras = [TAG_RE.sub(" ", p) for p in PARA_RE.findall(html)]
    text = " ".join(re.sub(r"\s+", " ", p).strip() for p in paras)
    return text.strip()


def run(lang: str, per_outlet: int, model_path: Path) -> dict:
    model = Model.load(model_path)
    rows = []
    for outlet, feed in FEEDS[lang]:
        try:
            links = rss_items(fetch(feed), per_outlet)
        except Exception as exc:  # network hiccup: record it, keep going
            print(f"  {outlet}: feed failed ({exc})", flush=True)
            continue
        got = 0
        for link in links:
            try:
                text = article_text(fetch(link))
            except Exception:
                continue
            if len(text) < 400:
                continue
            prepared = preprocess.prepare_arabic(text) if lang == "ar" else preprocess.prepare(text, strip_cues=True)
            if len(prepared.split()) < 30:
                continue
            result = model.score(prepared)
            rows.append({
                "outlet": outlet, "url": link, "chars": len(text),
                "p_real": round(result["p_real"], 4),
                "called_fake": result["p_real"] < 0.5,
            })
            got += 1
            if got >= per_outlet:
                break
        print(f"  {outlet}: {got} articles", flush=True)

    by_outlet = {}
    for r in rows:
        by_outlet.setdefault(r["outlet"], []).append(r["p_real"])
    summary = {
        "lang": lang,
        "n": len(rows),
        "called_fake_rate": round(sum(r["called_fake"] for r in rows) / max(len(rows), 1), 3),
        "by_outlet": {
            k: {"n": len(v), "mean_p_real": round(sum(v) / len(v), 3),
                "called_fake_rate": round(sum(1 for p in v if p < 0.5) / len(v), 3)}
            for k, v in by_outlet.items()
        },
    }
    return {"summary": summary, "rows": rows}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", required=True, choices=["en", "ar"])
    ap.add_argument("--per-outlet", type=int, default=8)
    ap.add_argument("--model", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    root = Path(__file__).resolve().parent.parent
    model_path = Path(args.model) if args.model else root / "models" / f"model_{args.lang}.json"
    data = run(args.lang, args.per_outlet, model_path)
    out = Path(args.out) if args.out else root / "artifacts" / f"probe_{args.lang}.json"
    out.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    print(json.dumps(data["summary"], indent=2, ensure_ascii=False))
