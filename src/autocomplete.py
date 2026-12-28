"""Title autocomplete (service 5a).

Design choice: a `match` query on the `title.autocomplete` sub-field (edge n-grams 3..15 at
index time, plain tokens at search time) with fuzziness AUTO, instead of the completion
suggester. Reasons: it matches words anywhere in the title ("opec oil" finds "IRAQ REJECTS NEW
OPEC OIL QUOTA"), it needs no extra field, and fuzziness handles one typo per word.

Rules:
  * input shorter than 3 characters  -> no suggestions
  * words shorter than 3 characters  -> ignored (the index has no n-grams below 3 characters)
  * exact matches are ranked above fuzzy (typo-corrected) matches
  * the collection has many duplicated headlines, so we over-fetch and de-duplicate
"""
import re

MIN_CHARS = 3
OVERFETCH = 15  # fetch size * OVERFETCH candidates, then de-duplicate


def normalize(title):
    return re.sub(r"\s+", " ", title).strip().lower()


def clean_query(text):
    """Return the query to send to Elasticsearch, or '' if there is nothing to suggest."""
    text = (text or "").strip()
    if len(text) < MIN_CHARS:
        return ""
    words = [w for w in re.findall(r"\w+", text) if len(w) >= MIN_CHARS]
    return " ".join(words)


def build_query(text):
    return {
        "bool": {
            "must": [
                {"match": {"title.autocomplete": {"query": text, "operator": "and", "fuzziness": "AUTO"}}}
            ],
            # exact (non-fuzzy) matches get a boost so they come first
            "should": [
                {"match": {"title.autocomplete": {"query": text, "operator": "and", "boost": 2}}}
            ],
        }
    }


def dedupe(titles, size):
    seen, out = set(), []
    for t in titles:
        key = normalize(t)
        if key in seen:
            continue
        seen.add(key)
        out.append(t)
        if len(out) == size:
            break
    return out


def suggest(es, index, text, size=10):
    """Top-`size` distinct titles for what the user has typed so far."""
    q = clean_query(text)
    if not q:
        return []
    res = es.search(
        index=index,
        size=size * OVERFETCH,
        query=build_query(q),
        source=["title"],
    )
    titles = [h["_source"]["title"] for h in res["hits"]["hits"]]
    # Keep exact prefixes ahead of fuzzy matches. Prefer concise headlines within a tier.
    def priority(title):
        words = re.findall(r"\w+", normalize(title))
        exact = all(any(word.startswith(term) for word in words) for term in q.lower().split())
        return (not exact, len(title.split()), normalize(title))

    return dedupe(sorted(titles, key=priority), size)
