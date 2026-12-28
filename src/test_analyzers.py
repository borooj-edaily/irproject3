"""Run the _analyze API on our analyzers and print the tokens (for the report).

Usage:
    python src/test_analyzers.py
"""
import argparse

from elasticsearch import Elasticsearch


def tokens(es, index, text, **kw):
    res = es.indices.analyze(index=index, text=text, **kw)
    return [t["token"] for t in res["tokens"]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--es", default="http://127.0.0.1:9211")
    ap.add_argument("--index", default="reuters_ir_1987")
    args = ap.parse_args()
    es = Elasticsearch(args.es)

    # 1) content analyzer: the example given in the project description
    text = "Showers continued throughout the week in <b>Bahia</b>"
    got = tokens(es, args.index, text, analyzer="content_analyzer")
    expected = ["shower", "continu", "throughout", "week", "bahia"]
    print("content_analyzer")
    print("  input:   ", text)
    print("  tokens:  ", got)
    print("  expected:", expected)
    print("  RESULT:  ", "PASS" if got == expected else "DIFFERENT (check and explain in report)")

    # 2) title (English analysis)
    text = "OPEC OUTPUT AND OIL PRICES"
    print("\ntitle")
    print("  input:   ", text)
    print("  tokens:  ", tokens(es, args.index, text, field="title"))

    # 3) title.autocomplete at index time: edge n-grams 3..15
    text = "BAHIA COCOA REVIEW"
    print("\ntitle.autocomplete (index time)")
    print("  input:   ", text)
    print("  tokens:  ", tokens(es, args.index, text, analyzer="autocomplete_index"))

    # 4) search-time analyzer for autocomplete (no n-grams)
    text = "cocao"
    print("\nautocomplete_search (query time)")
    print("  input:   ", text)
    print("  tokens:  ", tokens(es, args.index, text, analyzer="autocomplete_search"))


if __name__ == "__main__":
    main()
