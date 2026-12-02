"""npm daily downloads (api.npmjs.org) for tools that ship on npm instead of PyPI
(Evidence, Lightdash, Observable Framework, n8n, ...). Configured per tool in
stack.yaml with `npm: <package>`.

Incremental + idempotent: each run re-fetches from a few days before the last
stored date (npm finalises a day's count late), upserting by (npm_package, date).
History is kept. The range API silently truncates requests longer than 18 months,
so the first load is fetched in yearly chunks.
"""
import time
from datetime import date, timedelta

import duckdb
import requests

from de_ecosystem.settings import settings
from de_ecosystem.stack import stack

NPM_RANGE_URL = "https://api.npmjs.org/downloads/range/{start}:{end}/{package}"
CHUNK_DAYS = 365          # < the API's 18-month cap
REFETCH_DAYS = 3          # re-read the tail: the latest days can still be revised
MAX_RETRIES = 4


def date_chunks(start: date, end: date, days: int = CHUNK_DAYS) -> list[tuple[date, date]]:
    """Split [start, end] into inclusive windows of at most `days` days."""
    chunks = []
    while start <= end:
        stop = min(start + timedelta(days=days - 1), end)
        chunks.append((start, stop))
        start = stop + timedelta(days=1)
    return chunks


def _fetch_range(package: str, start: date, end: date) -> list[dict]:
    url = NPM_RANGE_URL.format(start=start.isoformat(), end=end.isoformat(), package=package)
    for attempt in range(MAX_RETRIES):
        resp = requests.get(url, timeout=20)
        if resp.status_code == 429:
            time.sleep(int(resp.headers.get("Retry-After", 2 ** (attempt + 1))))
            continue
        resp.raise_for_status()
        body = resp.json()
        # Guard against the silent truncation: the API answers with the window it used.
        if body.get("start") != start.isoformat():
            raise RuntimeError(f"npm API returned {body.get('start')}..{body.get('end')}, asked {start}..{end}")
        return body.get("downloads", [])
    raise RuntimeError(f"rate-limited after {MAX_RETRIES} attempts")


def load_npm(db_path: str = settings.db_path, packages: dict[str, str] | None = None) -> None:
    """Load npm daily downloads into DuckDB (idempotent upsert, keeps history).

    `packages` maps tool name -> npm package; defaults to every `npm:` in stack.yaml.
    """
    packages = packages or stack.npm_packages
    con = duckdb.connect(db_path)
    con.execute("""
        CREATE TABLE IF NOT EXISTS raw_npm_downloads (
            date         DATE,
            tool         TEXT,
            npm_package  TEXT,
            downloads    BIGINT,
            PRIMARY KEY (npm_package, date)
        )
    """)
    end = date.today() - timedelta(days=1)
    failed = []
    for tool, npm_package in packages.items():
        last = con.execute(
            "SELECT max(date) FROM raw_npm_downloads WHERE npm_package = ?", [npm_package]
        ).fetchone()[0]
        start = (last - timedelta(days=REFETCH_DAYS)) if last else stack.npm_start
        try:
            rows = []
            for chunk_start, chunk_end in date_chunks(start, end):
                rows += [
                    (r["day"], tool, npm_package, r["downloads"])
                    for r in _fetch_range(npm_package, chunk_start, chunk_end)
                ]
            con.executemany(
                "INSERT OR REPLACE INTO raw_npm_downloads (date, tool, npm_package, downloads) "
                "VALUES (?, ?, ?, ?)",
                rows,
            )
            print(f"  npm {npm_package:<28} {len(rows):>5} days from {start}")
        except Exception as exc:
            failed.append(npm_package)
            print(f"WARNING: npm fetch failed for {npm_package}: {exc}")
    if failed:
        print(f"WARNING: {len(failed)}/{len(packages)} npm packages missing: {', '.join(failed)}")
    con.close()
