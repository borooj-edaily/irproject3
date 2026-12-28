"""Plot the number of articles per day (5d) and save a PNG for the report.

Examples (from the project root, with Elasticsearch running):
    python src/plot_docs_over_time.py
    python src/plot_docs_over_time.py --q "crude oil"
    python src/plot_docs_over_time.py --q "crude oil" --lat 26.0 --lon 52.0 --radius-km 800   (needs geopoint, after A5)

Output goes to report/ by default.
"""
import argparse
import os
import sys

import matplotlib

matplotlib.use("Agg")  # save to a file, no window
import matplotlib.pyplot as plt  # noqa: E402
from elasticsearch import Elasticsearch  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analytics  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--es", default="http://127.0.0.1:9211")
    ap.add_argument("--index", default="reuters_ir_1987")
    ap.add_argument("--q", default=None)
    ap.add_argument("--date-from", default=None)
    ap.add_argument("--date-to", default=None)
    ap.add_argument("--lat", type=float, default=None)
    ap.add_argument("--lon", type=float, default=None)
    ap.add_argument("--radius-km", type=float, default=500)
    ap.add_argument("--out", default=None, help="PNG path (default: report/docs_over_time[_query].png)")
    args = ap.parse_args()

    es = Elasticsearch(args.es)
    res = analytics.docs_over_time(es, args.index, text=args.q, date_from=args.date_from, date_to=args.date_to,
                                   lat=args.lat, lon=args.lon, radius_km=args.radius_km)
    days = [b["date"] for b in res["buckets"]]
    counts = [b["count"] for b in res["buckets"]]
    print(f"matching articles: {res['total']}   days: {len(days)}   peak day: "
          f"{days[counts.index(max(counts))]} ({max(counts)})")

    title = "Articles per day" + (f" - query: {args.q!r}" if args.q else " - all articles")
    if args.lat is not None and args.lon is not None:
        title += f" - within {args.radius_km:g} km of ({args.lat:g}, {args.lon:g})"

    fig, ax = plt.subplots(figsize=(11, 4.5))
    ax.bar(range(len(days)), counts, width=1.0, color="#1F3864")
    step = max(1, len(days) // 12)
    ax.set_xticks(range(0, len(days), step))
    ax.set_xticklabels([days[i] for i in range(0, len(days), step)], rotation=45, ha="right")
    ax.set_ylabel("articles")
    ax.set_title(title, fontsize=10)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()

    out = args.out
    if not out:
        os.makedirs("report", exist_ok=True)
        slug = "".join(c if c.isalnum() else "_" for c in args.q) if args.q else "all"
        out = os.path.join("report", f"docs_over_time_{slug}.png")
    fig.savefig(out, dpi=150)
    print("saved:", out)


if __name__ == "__main__":
    main()
