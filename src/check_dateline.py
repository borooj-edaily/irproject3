"""Find which articles lack a DATELINE (one more than the project description says).

Usage:
    python src/check_dateline.py
"""
import json
import sys
from collections import Counter

path = sys.argv[1] if len(sys.argv) > 1 else "data/articles.jsonl"

counts = Counter()
norm_without = []        # normal articles with no dateline
other_with = []          # BRIEF/UNPROC that do have a dateline

with open(path, encoding="utf-8") as f:
    for line in f:
        a = json.loads(line)
        has = bool(a["dateline"])
        counts[(a["doc_type"], has)] += 1
        if a["doc_type"] == "NORM" and not has:
            norm_without.append(a)
        if a["doc_type"] != "NORM" and has:
            other_with.append(a)

print("doc_type / has_dateline -> count")
for (t, has), n in sorted(counts.items()):
    print(f"  {t:7} {'yes' if has else 'NO ':3} -> {n}")

print(f"\nNORM articles without dateline: {len(norm_without)}")
for a in norm_without[:10]:
    print(f"  id={a['id']}  date={a['date']}  title={a['title'][:60]!r}")

print(f"\nBRIEF/UNPROC articles WITH a dateline: {len(other_with)}")
for a in other_with[:10]:
    print(f"  id={a['id']}  type={a['doc_type']}  dateline={a['dateline']!r}")
