"""Test the autocomplete service (A7) directly against Elasticsearch.

Run it with the Run button in VS Code (no terminal commands, no uvicorn needed).
Elasticsearch must be running (docker compose up -d) and the index 'reuters' filled.
"""
import os
import sys

from elasticsearch import Elasticsearch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import autocomplete as ac  # noqa: E402

ES_URL = "http://127.0.0.1:9211"
INDEX = "reuters_ir_1987"

es = Elasticsearch(ES_URL)

# (what the user types, check on the result, what we expect)
CASES = [
    ("co", lambda r: len(r) == 0, "nothing (fewer than 3 characters)"),
    ("coc", lambda r: "BAHIA COCOA REVIEW" in r, "cocoa titles"),
    ("cocao", lambda r: "BAHIA COCOA REVIEW" in r, "the same cocoa titles (one typo)"),
    ("opec oil", lambda r: any("OPEC" in t.upper() for t in r), "titles about OPEC and oil"),
]

failed = 0
for text, check, expected in CASES:
    results = ac.suggest(es, INDEX, text, size=10)
    ok = check(results)
    failed += not ok
    print(f"\n[{'PASS' if ok else 'FAIL'}] typed: {text!r}   expected: {expected}")
    print(f"       {len(results)} suggestion(s), duplicates: {len(results) - len({ac.normalize(t) for t in results})}")
    for t in results:
        print("       -", t)

print("\n" + ("ALL CASES PASSED" if failed == 0 else f"{failed} CASE(S) FAILED"))

if failed:
    raise SystemExit(1)
