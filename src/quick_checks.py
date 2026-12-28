"""Quick sanity checks on the index: count, text search, autocomplete, date histogram.

Usage:
    python src/quick_checks.py
"""
import argparse

from elasticsearch import Elasticsearch


def autocomplete(es, index, text, size=10):
    if len(text.strip()) < 3:
        return []  # suggestions start after the 3rd character
    res = es.search(
        index=index,
        size=size,
        query={"match": {"title.autocomplete": {"query": text, "fuzziness": "AUTO", "operator": "and"}}},
        source=["title"],
    )
    return [h["_source"]["title"] for h in res["hits"]["hits"]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--es", default="http://127.0.0.1:9211")
    ap.add_argument("--index", default="reuters_ir_1987")
    args = ap.parse_args()
    es = Elasticsearch(args.es)

    print("1) document count:", es.count(index=args.index)["count"], "(expected 21578)")

    print("\n2) BM25 search: 'cocoa harvest' (title^3, content)")
    res = es.search(
        index=args.index, size=5, source=["title", "date"],
        query={"multi_match": {"query": "cocoa harvest", "fields": ["title^3", "content"]}},
    )
    for h in res["hits"]["hits"]:
        print(f"   {h['_score']:.2f}  {h['_source']['date']}  {h['_source']['title']}")

    print("\n3) autocomplete")
    for text in ["co", "coc", "cocao", "opec oil"]:
        titles = autocomplete(es, args.index, text, size=5)
        print(f"   {text!r:11} -> {len(titles)} results")
        for t in titles:
            print(f"        {t}")

    print("\n4) articles per month (date_histogram)")
    res = es.search(
        index=args.index, size=0,
        aggs={"per_month": {"date_histogram": {"field": "date", "calendar_interval": "1M", "format": "yyyy-MM"}}},
    )
    for b in res["aggregations"]["per_month"]["buckets"]:
        print(f"   {b['key_as_string']}  {b['doc_count']}")


if __name__ == "__main__":
    main()
