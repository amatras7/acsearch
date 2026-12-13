"""Adapt PaperPulse sources to the acsearch snapshot without replacing the reader."""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlsplit

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "vendor" / "PaperPulse" / "scripts"))
import fetch as pulse

SITE = ROOT / "site"
UPSTREAM = "https://zengzichao.github.io/PaperPulse/data/"
PUBLISHED = "https://amatras7.github.io/acsearch/papers.json"
SOURCES = json.loads(pulse.SOURCES_PATH.read_text(encoding="utf8"))


def read_json(url):
    response = requests.get(url, timeout=25)
    response.raise_for_status()
    return response.json()


def rss(source, days):
    return pulse.fetch_rss(source["name"], source["url"], days)


def pubmed(source, days):
    return pulse.fetch_pubmed(source["name"], source["term"], days,
                              source.get("datetype", "pdat"), source.get("pubmed_name"))


def collect(days):
    articles = []
    failures = []
    def fetch_one(task):
        kind, source = task
        try:
            rows, error = (rss if kind == "rss" else pubmed)(source, days)
            if error:
                failures.append(source["name"])
                print(source["name"], error, flush=True)
            return rows
        except Exception as exc:
            failures.append(source["name"])
            print(source["name"], str(exc), flush=True)
            return []

    with ThreadPoolExecutor(max_workers=5) as feeds:
        pending = [feeds.submit(fetch_one, ("rss", s)) for s in SOURCES["rss"] if s.get("enabled", True)]
        for source in SOURCES["pubmed"]:
            if source.get("enabled", True):
                articles.extend(fetch_one(("pubmed", source)))
        for future in pending:
            articles.extend(future.result())
    return articles, failures

def append_groups(snapshot):
    groups = snapshot["journalGroups"]
    known = set(snapshot["journals"])
    for sources in SOURCES.values():
        for source in sources:
            name = source["name"]
            if not source.get("enabled", True) or name in known:
                continue
            group = source["publisher"]
            if group == "Oxford" or name in ("Genomics Proteomics & Bioinformatics", "Journal of Evolutionary Biology"):
                group = "Oxford University Press"
            groups.setdefault(group, []).append(name)
            snapshot["journals"].append(name)
            known.add(name)
    return known


def doi_of(article):
    doi = next((k[4:] for k in pulse.article_keys(article) if k.startswith("doi:")), "")
    if not doi:
        link = urlsplit(article.get("link") or "")
        if link.hostname in {"doi.org", "dx.doi.org"}:
            doi = link.path.lstrip("/").lower()
    return doi


def identity(article):
    doi = doi_of(article)
    if doi:
        return "doi:" + doi
    if article.get("pmid"):
        return "pmid:" + str(article["pmid"])
    return "link:" + (article.get("link") or "")


def merge(snapshot, previous, articles, reference):
    today = snapshot["updatedAt"][:10]
    first = (date.fromisoformat(today) - timedelta(days=29)).isoformat()
    known = append_groups(snapshot)
    index = {}
    rows = []

    def add(paper):
        if paper["journal"] not in known:
            return
        keys = pulse.article_keys(paper)
        if paper.get("pmid"):
            keys.add("pmid:" + str(paper["pmid"]))
        if paper.get("link"):
            keys.add("link:" + paper["link"])
        key = identity(paper)
        existing = index.get(key)
        if existing is None:
            for alias in sorted(keys):
                candidate = index.get(alias)
                if candidate is None:
                    continue
                if candidate.get("doi") and paper.get("doi") and candidate["doi"] != paper["doi"]:
                    continue
                if candidate.get("pmid") and paper.get("pmid") and str(candidate["pmid"]) != str(paper["pmid"]):
                    continue
                existing = candidate
                break
        if existing is None:
            existing = paper
            rows.append(existing)
        else:
            for field in ("doi", "pmid", "link", "authors", "date", "abstract"):
                if not existing.get(field) and paper.get(field):
                    existing[field] = paper[field]
            if existing.get("articleType") == "期刊文章" and paper.get("articleType"):
                existing["articleType"] = paper["articleType"]
            if not existing.get("indexedDate") and paper.get("indexedDate"):
                existing.update(indexedDate=paper["indexedDate"], indexedSource=paper["indexedSource"])
        for alias in keys:
            index.setdefault(alias, existing)
        index[key] = existing

    for paper in snapshot["papers"] + previous:
        if any(first <= (paper.get(field) or "") <= today for field in ("date", "indexedDate")):
            add(paper)

    def ingest(article, day):
        if not pulse.is_real_article(article["title"]):
            return
        doi = doi_of(article)
        link = article.get("link") or ""
        if not re.match(r"^https?://", link, re.I):
            link = ""
        if not (doi or article.get("pmid") or link):
            return
        kind = article.get("article_type")
        types = {"Review": "综述", "Published Erratum": "更正", "Journal Article": "期刊文章",
                 "Research Article": "研究论文", "Original Article": "研究论文", "Editorial": "社论"}
        add(dict(title=article["title"], journal=article["journal"], doi=doi,
                 pmid=article.get("pmid"), link=link, authors=article.get("authors") or [],
                 date=article.get("pub_date"), indexedDate=day, indexedSource="首次采集",
                 articleType=types.get(kind, kind or "期刊文章"), abstract=article.get("abstract")))

    first_seen = {}
    for day, batch in sorted(reference.items()):
        for article in batch:
            first_seen.setdefault(identity(article), day)
    for article in articles:
        ingest(article, first_seen.get(identity(article), today))
    before = set(index)
    for day, batch in sorted(reference.items()):
        for article in batch:
            ingest(article, day)
    snapshot["papers"] = sorted(rows, key=lambda row: row.get("date") or "", reverse=True)
    report = {}
    for day, batch in reference.items():
        ids = {identity(a) for a in batch if doi_of(a)}
        links = [a for a in batch if not doi_of(a)]
        report[day] = {"total": len(batch), "dois": len(ids), "beforeReconciliation": len(ids & before),
                       "matched": len(ids & index.keys()), "missing": sorted(ids - index.keys()),
                       "withoutDoi": len(links), "matchedWithoutDoi": sum(identity(a) in index for a in links)}
    return report


def main():
    output = SITE / "papers.json"
    snapshot = json.loads(output.read_bytes())
    try:
        published = read_json(PUBLISHED)
        previous = published["papers"]
    except (requests.RequestException, ValueError, KeyError):
        raise SystemExit("Previous deployment unavailable; preserving the live archive")
    days = pulse.get_accept_dates(7)
    articles, failures = collect(days)
    reference = {}
    errors = []
    try:
        dates = read_json(UPSTREAM + "index.json")["dates"][:7]
    except (requests.RequestException, ValueError, KeyError):
        dates = []
        errors.append("index")
    for day in dates:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) or day not in pulse.get_accept_dates(30):
            continue
        try:
            data = read_json(UPSTREAM + day + ".json")
            reference[day] = [a for batch in data["journals"].values() for a in batch]
        except (requests.RequestException, ValueError, KeyError):
            errors.append(day)
    append_groups(snapshot)
    for group, journals in published.get("journalGroups", {}).items():
        for name in journals:
            if name not in snapshot["journals"]:
                snapshot["journalGroups"].setdefault(group, []).append(name)
                snapshot["journals"].append(name)
    for batch in reference.values():
        for article in batch:
            name = article["journal"]
            if name not in snapshot["journals"]:
                snapshot["journalGroups"].setdefault("PaperPulse 新增期刊", []).append(name)
                snapshot["journals"].append(name)
    report = merge(snapshot, previous, articles, reference)
    audit = dict(updatedAt=snapshot["updatedAt"], days=report, unavailable=errors,
                 failedSources=failures, collected=len(articles))
    print(json.dumps(audit, ensure_ascii=False))
    (SITE / "coverage.json").write_text(json.dumps(audit, ensure_ascii=False), encoding="utf8")
    output.write_text(json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")), encoding="utf8")


if __name__ == "__main__":
    main()
