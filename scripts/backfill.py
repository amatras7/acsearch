"""Build the fixed 2026 literature archive from the configured primary sources."""
import json
from datetime import date, timedelta
from pathlib import Path
from tempfile import gettempdir
from time import sleep

from update import ROOT, OUTPUT, SOURCE_ERRORS, fetch_journal, fetch_pubmed, merge_paper

START = date(2026, 1, 1)
END = date(2026, 11, 26)
CACHE = Path(gettempdir()) / f"acsearch-{START}-{END}"


def collect(task):
    journal, source = task
    path = CACHE / f"{journal['issn']}-{source}.json"
    if path.exists():
        return path
    for attempt in range(5):
        try:
            if source == "pubmed":
                rows = fetch_pubmed(journal, START, END)
            else:
                start = START - timedelta(days=int(source == "created-date"))
                rows = fetch_journal(journal, start, END, source)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf8")
            tmp.replace(path)
            print(journal["name"], source, len(rows), flush=True)
            return path
        except SOURCE_ERRORS:
            if attempt == 4:
                raise
            sleep(2 ** attempt)


def main():
    CACHE.mkdir(exist_ok=True)
    journals = json.loads((ROOT / "journals.json").read_text(encoding="utf8"))
    tasks = [(j, s) for j in journals for s in ("pub-date", "created-date")]
    paths = [collect(task) for task in tasks]
    paths.extend(collect((j, "pubmed")) for j in journals if j.get("pubmed"))
    papers = {}
    for path in paths:
        for paper in json.loads(path.read_text(encoding="utf8")):
            merge_paper(papers, paper)
    for paper in json.loads(OUTPUT.read_text(encoding="utf8"))["papers"]:
        merge_paper(papers, paper)
    months = {}
    for paper in papers.values():
        for month in {day[:7] for field in ("date", "indexedDate") if
                      (day := paper.get(field)) and START.isoformat() <= day <= END.isoformat()}:
            months.setdefault(month, []).append(paper)
    archive = OUTPUT.parent / "archive"
    archive.mkdir(exist_ok=True)
    for month, rows in sorted(months.items()):
        (archive / f"{month}.json").write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
        print(month, len(rows))
    (archive / "index.json").write_text(json.dumps(sorted(months)), encoding="utf8")


if __name__ == "__main__":
    main()
