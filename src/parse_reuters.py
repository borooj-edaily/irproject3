"""Parse the Reuters-21578 SGML files into clean dictionaries (Task 1).

Usage:
    python src/parse_reuters.py --input data/raw --output data/articles.jsonl
"""
import argparse
import glob
import html
import json
import os
import re
import sys
from datetime import datetime

REUTERS_RE = re.compile(r"<REUTERS([^>]*)>(.*?)</REUTERS>", re.S)
ATTR_RE = re.compile(r'(\w+)="([^"]*)"')
CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
TAG_RE = re.compile(r"<[^>]+>")


def clean(text):
    """Decode entities, drop control chars, collapse whitespace."""
    text = html.unescape(text)
    text = CTRL_RE.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip()


def first(tag, block):
    m = re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", block, re.S)
    return m.group(1) if m else None


def d_list(tag, block):
    inner = first(tag, block)
    if not inner:
        return []
    return [clean(x) for x in re.findall(r"<D>(.*?)</D>", inner, re.S) if clean(x)]


def parse_date(raw):
    """'26-FEB-1987 15:01:01.79' -> '1987-02-26T15:01:01'."""
    if not raw:
        return None
    m = re.search(r"(\d{1,2})-([A-Za-z]{3})-(\d{4})\s+(\d{1,3}):(\d{2}):(\d{2})", raw)
    if not m:
        return None
    d, mon, y, hh, mm, ss = m.groups()
    try:
        base = datetime.strptime(f"{d}-{mon.title()}-{y}", "%d-%b-%Y")
    except ValueError:
        return None
    hh = int(hh)
    if hh > 23:
        # known typo in the data, e.g. NEWID 17192 has '605:12:19': keep the last two digits ('05')
        hh = int(str(hh)[-2:])
    try:
        base = base.replace(hour=hh, minute=int(mm), second=int(ss))
    except ValueError:
        pass  # invalid time of day: keep the date at 00:00:00
    return base.isoformat()


def parse_authors(raw):
    """'By Cal Mankowski, Reuters' -> [{'first_name','last_name','email': None}]. Never invents data."""
    if not raw:
        return []
    s = clean(raw)
    s = re.sub(r"^by\s+", "", s, flags=re.I)
    s = re.sub(r",?\s*reuters.*$", "", s, flags=re.I)  # drop ', Reuters' and anything after
    authors = []
    for name in re.split(r"\s+and\s+|;|,", s):
        name = name.strip()
        if not name:
            continue
        parts = name.split()
        if len(parts) == 1:
            first_name, last_name = "", parts[0]
        else:
            first_name, last_name = " ".join(parts[:-1]), parts[-1]
        authors.append({"first_name": first_name, "last_name": last_name, "email": None})
    return authors


def strip_trailing_reuter(body):
    return re.sub(r"\s*Reuter\s*$", "", body).strip()


def parse_article(attrs, block):
    attrs = dict(ATTR_RE.findall(attrs))
    text_open = re.search(r"<TEXT([^>]*)>", block)
    text_attrs = dict(ATTR_RE.findall(text_open.group(1))) if text_open else {}
    text_type = text_attrs.get("TYPE", "NORM")  # NORM, BRIEF or UNPROC

    title_raw = first("TITLE", block)
    body_raw = first("BODY", block)
    dateline_raw = first("DATELINE", block)

    title = clean(title_raw) if title_raw else ""
    content = strip_trailing_reuter(clean(body_raw)) if body_raw else ""
    dateline = clean(dateline_raw).rstrip("-").strip() if dateline_raw else ""

    has_title, has_body, has_dateline = bool(title), bool(content), bool(dateline)

    if text_type == "UNPROC" and not content:
        # raw unparsed text, no TITLE/BODY tags: use the whole text as content
        raw = first("TEXT", block) or ""
        content = strip_trailing_reuter(clean(raw))
        if not title and content:
            # title = first non-empty line of the raw text (usually the headline), capped at 100 chars
            lines = [clean(l) for l in html.unescape(raw).splitlines()]
            line = next((l for l in lines if l), content)
            title = line.lstrip("<").strip()[:100]
    if not content and title:
        content = title  # BRIEF: title only, so search still works on content

    return {
        "id": attrs.get("NEWID", ""),
        "title": title,
        "content": content,
        "date": parse_date(first("DATE", block)),
        "dateline": dateline,
        "places": d_list("PLACES", block),
        "topics": d_list("TOPICS", block),
        "authors": parse_authors(first("AUTHOR", block)),
        "doc_type": text_type,
        "_had_title": has_title,
        "_had_body": has_body,
        "_had_dateline": has_dateline,
    }


def iter_articles(input_dir):
    files = sorted(glob.glob(os.path.join(input_dir, "*.sgm")))
    if not files:
        raise FileNotFoundError(f"no .sgm files found in {input_dir}")
    for path in files:
        with open(path, "r", encoding="latin-1") as f:
            data = f.read()
        for attrs, block in REUTERS_RE.findall(data):
            yield parse_article(attrs, block)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="data/raw")
    ap.add_argument("--output", default="data/articles.jsonl")
    args = ap.parse_args()

    os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
    stats = {"total": 0, "no_title": 0, "no_body": 0, "no_dateline": 0,
             "no_date": 0, "BRIEF": 0, "UNPROC": 0, "with_authors": 0}
    ids = set()
    with open(args.output, "w", encoding="utf-8") as out:
        for a in iter_articles(args.input):
            stats["total"] += 1
            stats["no_title"] += not a.pop("_had_title")
            stats["no_body"] += not a.pop("_had_body")
            stats["no_dateline"] += not a.pop("_had_dateline")
            stats["no_date"] += a["date"] is None
            stats["with_authors"] += bool(a["authors"])
            if a["doc_type"] in ("BRIEF", "UNPROC"):
                stats[a["doc_type"]] += 1
            ids.add(a["id"])
            out.write(json.dumps(a, ensure_ascii=False) + "\n")

    print(f"Articles read:        {stats['total']}  (expected 21578)")
    print(f"Unique ids:           {len(ids)}")
    print(f"Lack title:           {stats['no_title']}")
    print(f"Lack body:            {stats['no_body']}")
    print(f"Lack dateline:        {stats['no_dateline']}")
    print(f"Lack date:            {stats['no_date']}")
    print(f"TYPE=BRIEF / UNPROC:  {stats['BRIEF']} / {stats['UNPROC']}")
    print(f"With author byline:   {stats['with_authors']}")
    print(f"Written to:           {args.output}")
    if stats["total"] != len(ids):
        print("WARNING: duplicate ids found", file=sys.stderr)


if __name__ == "__main__":
    main()