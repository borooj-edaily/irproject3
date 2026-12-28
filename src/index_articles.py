"""Index the parsed articles into Elasticsearch with the _bulk API (Task 4).

Re-runnable: deletes and recreates the index every time, logs failures,
prints the final document count.

Usage:
    python src/index_articles.py
    python src/index_articles.py --extracted data/extracted.jsonl
"""
import argparse
import json
import os
import sys
import numpy as np
from extract import joined

from elasticsearch import Elasticsearch, helpers

HERE = os.path.dirname(os.path.abspath(__file__))

# fields copied from articles.jsonl (must exist in mapping.json: dynamic is strict)
ARTICLE_FIELDS = ["title", "content", "date", "dateline", "doc_type", "places", "topics", "authors"]
# Extraction and representative point fields
EXTRA_FIELDS = ["temporal_expressions", "georeferences", "geopoint", "geopoint_source"]


def recreate_index(es, index, mapping_path):
    with open(mapping_path, "r", encoding="utf-8") as f:
        body = json.load(f)
    if es.indices.exists(index=index):
        if os.getenv("REUTERS_STARTUP") == "1":
            raise RuntimeError("Refusing to overwrite an index during startup.")
        es.indices.delete(index=index)
        print(f"Deleted existing index '{index}'")
    es.indices.create(index=index, settings=body["settings"], mappings=body["mappings"])
    print(f"Created index '{index}'")


def load_extra(path):
    """id -> dict with the extra fields (only if --extracted was given)."""
    extra = {}
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            if str(d["id"]) in extra:
                raise ValueError("Duplicate extraction ID")
            extra[str(d["id"])] = {k: d[k] for k in EXTRA_FIELDS if k in d and d[k] not in (None, [], "")}
    return extra


def make_action(index, article, extra):
    doc = {k: article[k] for k in ARTICLE_FIELDS if k in article}
    if extra:
        doc.update(extra.get(str(article["id"]), {}))
    return {"_index": index, "_id": str(article["id"]), "_source": doc}


def actions(index, articles_path, extra, vectors):
    with open(articles_path, "r", encoding="utf-8") as f:
        for line in f:
            article = json.loads(line)
            action = make_action(index, article, extra)
            if joined(article):
                action["_source"]["content_vector"] = vectors[int(article["id"])].tolist()
            yield action


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--es", default="http://127.0.0.1:9200")
    ap.add_argument("--index", default="reuters_ir_1987")
    ap.add_argument("--articles", default="data/articles.jsonl")
    ap.add_argument("--extracted", default="data/extracted.jsonl")
    ap.add_argument("--mapping", default=os.path.join(HERE, "mapping.json"))
    ap.add_argument("--batch", type=int, default=1000)
    ap.add_argument("--vectors", default="data/embeddings.npy")
    args = ap.parse_args()
    if args.index != "reuters_ir_1987" or not 500 <= args.batch <= 2000:
        ap.error("Use the dedicated reuters_ir_1987 index and batches of 500-2000")

    es = Elasticsearch(args.es, request_timeout=120)
    extra = load_extra(args.extracted)
    vectors = np.load(args.vectors, allow_pickle=False)
    if vectors.shape != (21579,384):
        raise ValueError("Unexpected vector dimensions")
    seen = set()
    with open(args.articles, encoding="utf8") as raw:
        for line in raw:
            doc = json.loads(line)
            key = doc["id"]
            if key in seen or not doc["date"] or key not in extra or "geopoint_source" not in extra[key]:
                raise ValueError(f"Invalid document or extraction {key}")
            seen.add(key)
            if joined(doc) and not np.isclose(np.linalg.norm(vectors[int(key)]),1):
                raise ValueError(f"Invalid embedding {key}")
    if seen != set(extra) or seen != set(map(str,range(1,21579))):
        raise ValueError("Incomplete corpus")
    recreate_index(es, args.index, args.mapping)

    ok, failed = 0, 0
    for success, info in helpers.streaming_bulk(
        es, actions(args.index, args.articles, extra, vectors),
        chunk_size=args.batch, raise_on_error=False, raise_on_exception=False,
    ):
        if success:
            ok += 1
        else:
            failed += 1
            if failed <= 10:  # log the first failures only
                print("FAILED:", json.dumps(info, ensure_ascii=False)[:500], file=sys.stderr)
        if (ok + failed) % 5000 == 0:
            print(f"  ... {ok + failed} processed")

    es.indices.refresh(index=args.index)
    count = es.count(index=args.index)["count"]
    print(f"\nIndexed OK:   {ok}")
    print(f"Failed:       {failed}")
    print(f"Doc count:    {count}  (expected 21578)")


    if failed or ok != 21578 or count != ok:
        raise RuntimeError("Incomplete bulk load")


if __name__ == "__main__":
    main()

