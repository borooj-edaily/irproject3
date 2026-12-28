"""Delete (if it exists) and recreate the Elasticsearch index from src/mapping.json.

Usage:
    python src/create_index.py
    python src/create_index.py --index reuters_ir_1987 --es http://127.0.0.1:9211
"""
import argparse
import json
import os

from elasticsearch import Elasticsearch

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--es", default="http://127.0.0.1:9200")
    ap.add_argument("--index", default="reuters_ir_1987")
    ap.add_argument("--mapping", default=os.path.join(HERE, "mapping.json"))
    args = ap.parse_args()

    with open(args.mapping, "r", encoding="utf-8") as f:
        body = json.load(f)

    if args.index != 'reuters_ir_1987':
        ap.error('Use the dedicated reuters_ir_1987 index')
    es = Elasticsearch(args.es)
    if es.indices.exists(index=args.index):
        es.indices.delete(index=args.index)
        print(f"Deleted existing index '{args.index}'")

    es.indices.create(index=args.index, settings=body["settings"], mappings=body["mappings"])
    print(f"Created index '{args.index}'")

    props = es.indices.get_mapping(index=args.index)[args.index]["mappings"]["properties"]
    print("Fields:", ", ".join(sorted(props)))


if __name__ == "__main__":
    main()
