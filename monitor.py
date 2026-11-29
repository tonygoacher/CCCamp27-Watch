#!/usr/bin/env python3
"""Monitor public feeds and web search for Chaos Communication Camp 2027."""

from __future__ import annotations

import html
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, parse_qsl, quote_plus, urlencode, urlsplit, urlunsplit

import feedparser
import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
SETTINGS_PATH = ROOT / "config" / "settings.json"
FEEDS_PATH = ROOT / "config" / "feeds.json"
STATE_PATH = ROOT / "data" / "seen.json"
SESSION = requests.Session()

CAMP_RE = re.compile(
    r"(chaos\s+communication\s+camp|\bcccamp\s*27\b|\bcamp\s*27\b)",
    re.IGNORECASE,
)
YEAR_RE = re.compile(r"(2027|#CCCamp27|#CCCamp2027)", re.IGNORECASE)


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def clean_text(value: str) -> str:
    value = re.sub(r"<[^>]+>", " ", value or "")
    return re.sub(r"\s+", " ", html.unescape(value)).strip()


def parse_date(value: str | None) -> datetime | None:
    """Parse RSS dates and ISO-8601 dates returned by search APIs."""
    if not value:
        return None
    try:
        result = parsedate_to_datetime(value)
    except (TypeError, ValueError, OverflowError):
        try:
            result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except (TypeError, ValueError, OverflowError):
            return None
    if result.tzinfo is None:
        result = result.replace(tzinfo=timezone.utc)
    return result.astimezone(timezone.utc)


def relevant(title: str, summary: str, link: str) -> bool:
    text = f"{title} {summary} {link}"
    return bool(CAMP_RE.search(text) and YEAR_RE.search(text))


def normalise_url(url: str) -> str:
    """Remove common tracking parameters and fragments from a URL."""
    parts = urlsplit(url)
    # DuckDuckGo wraps outbound links in a redirect URL with an 'uddg' value.
    wrapped = parse_qs(parts.query).get("uddg")
    if wrapped:
        parts = urlsplit(wrapped[0])
    tracking = {"fbclid", "gclid", "utm_source", "utm_medium", "utm_campaign", "ref"}
    query = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if key.lower() not in tracking
    ]
    return urlunsplit((
        parts.scheme,
        parts.netloc.lower(),
        parts.path.rstrip("/"),
        urlencode(query),
        "",
    ))


def fetch_feed(feed: dict[str, str], timeout: int,
               user_agent: str) -> list[dict[str, Any]]:
    name, url = feed.get("name", feed["url"]), feed["url"]
    try:
        response = SESSION.get(url, timeout=timeout, headers={"User-Agent": user_agent})
        response.raise_for_status()
        parsed = feedparser.parse(response.content)
        items = []
        for entry in parsed.entries:
            title = clean_text(entry.get("title", "Untitled"))
            summary = clean_text(entry.get("summary", entry.get("description", "")))
            link = entry.get("link", url)
            if not relevant(title, summary, link):
                continue
            published = parse_date(entry.get("published") or entry.get("updated"))
            items.append({
                "title": title,
                "url": link,
                "source": name,
                "date": published.isoformat() if published else "",
                "summary": summary[:500],
            })
        print(f"[feed] {name}: {len(items)} relevant item(s)")
        return items
    except (requests.RequestException, ValueError, KeyError) as exc:
        print(f"[feed] WARNING {name}: {exc}", file=sys.stderr)
        return []


def fetch_search(query: str, limit: int, timeout: int,
                 user_agent: str) -> list[dict[str, Any]]:
    """Use DuckDuckGo public HTML results as a best-effort discovery channel."""
    url = "https://html.duckduckgo.com/html/?q=" + quote_plus(query)
    try:
        response = SESSION.get(
            url,
            timeout=timeout,
            headers={"User-Agent": user_agent, "Accept-Language": "en-GB,en;q=0.9"},
        )
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        items = []
        for result in soup.select(".result"):
            anchor = result.select_one(".result__a")
            snippet = result.select_one(".result__snippet")
            if not anchor or not anchor.get("href"):
                continue
            title = clean_text(anchor.get_text(" ", strip=True))
            link = anchor["href"]
            summary = clean_text(snippet.get_text(" ", strip=True)) if snippet else ""
            link = normalise_url(link)
            if not relevant(title, summary, link):
                continue
            items.append({
                "title": title,
                "url": link,
                "source": f"Web search: {query}",
                "date": "",
                "summary": summary[:500],
            })
            if len(items) >= limit:
                break
        print(f"[search] {query}: {len(items)} relevant item(s)")
        return items
    except requests.RequestException as exc:
        print(f"[search] WARNING {query}: {exc}", file=sys.stderr)
        return []


def fetch_hacker_news(query: str, limit: int, timeout: int,
                      user_agent: str) -> list[dict[str, Any]]:
    """Search Hacker News stories and comments through the public Algolia API."""
    url = (
        "https://hn.algolia.com/api/v1/search_by_date?"
        + urlencode({"query": query, "hitsPerPage": limit})
    )
    try:
        response = SESSION.get(url, timeout=timeout, headers={"User-Agent": user_agent})
        response.raise_for_status()
        payload = response.json()
        items = []
        for hit in payload.get("hits", []):
            object_id = str(hit.get("objectID", ""))
            title = clean_text(hit.get("title") or hit.get("story_title") or "Hacker News comment")
            summary = clean_text(
                hit.get("story_text") or hit.get("comment_text") or ""
            )
            link = f"https://news.ycombinator.com/item?id={object_id}"
            if not relevant(title, summary, link):
                continue
            created = hit.get("created_at")
            published = parse_date(created) if created else None
            external = hit.get("url")
            if external:
                summary = (summary + f" (External link: {external})").strip()
            items.append({
                "title": title,
                "url": link,
                "source": f"Hacker News via Algolia: {query}",
                "date": published.isoformat() if published else "",
                "summary": summary[:500],
            })
        print(f"[hacker-news] {query}: {len(items)} relevant item(s)")
        return items
    except (requests.RequestException, ValueError) as exc:
        print(f"[hacker-news] WARNING {query}: {exc}", file=sys.stderr)
        return []


def load_seen() -> set[str]:
    try:
        return set(load_json(STATE_PATH).get("seen", []))
    except (OSError, json.JSONDecodeError):
        return set()


def save_seen(seen: set[str]) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(
        json.dumps({"seen": sorted(seen)}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def create_issue(title: str, body: str) -> None:
    token = os.environ.get("GITHUB_TOKEN")
    repository = os.environ.get("GITHUB_REPOSITORY")
    if not token or not repository:
        print("[issue] Missing GitHub environment; report follows:\n" + body)
        return

    response = SESSION.post(
        f"https://api.github.com/repos/{repository}/issues",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "CCCamp27-Watch",
        },
        json={"title": title, "body": body, "assignees": ["tonygoacher"]},
        timeout=30,
    )
    response.raise_for_status()
    print(f"[issue] Created {response.json().get('html_url', 'GitHub issue')}")


def main() -> int:
    settings = load_json(SETTINGS_PATH)
    feeds = load_json(FEEDS_PATH).get("feeds", [])
    timeout = int(settings.get("request_timeout_seconds", 20))
    user_agent = settings.get("user_agent", "CCCamp27-Watch/1.0")
    cutoff = datetime.now(timezone.utc) - timedelta(
        days=int(settings.get("max_age_days", 730))
    )
    max_results = int(settings.get("max_results_per_query", 15))

    candidates: list[dict[str, Any]] = []
    for feed in feeds:
        candidates.extend(fetch_feed(feed, timeout, user_agent))
        time.sleep(1)

    for query in settings.get("search_terms", []):
        candidates.extend(fetch_search(query, max_results, timeout, user_agent))
        time.sleep(2)

    for query in settings.get("hacker_news_search_terms", []):
        candidates.extend(fetch_hacker_news(query, max_results, timeout, user_agent))
        time.sleep(1)

    seen = load_seen()
    fresh: dict[str, dict[str, Any]] = {}
    for item in candidates:
        url = normalise_url(item.get("url", ""))
        if not url or url in seen:
            continue
        published = parse_date(item.get("date"))
        if published and published < cutoff:
            continue
        item["url"] = url
        fresh.setdefault(url, item)

    if not fresh:
        print("[result] No new relevant items.")
        return 0

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    items = sorted(fresh.values(), key=lambda item: item.get("date", ""), reverse=True)
    report = [
        "# New CCCamp 2027 findings",
        "",
        f"Found **{len(items)} new item(s)** during the scan at {now}.",
        "",
        "> Automated discovery only. Verify information at its source. Community",
        "> posts are not official announcements.",
        "",
    ]
    for item in items:
        report.extend([
            f"## {item['title']}",
            "",
            f"- **Source:** {item['source']}",
            f"- **Published:** {item['date'] or 'Date not supplied'}",
            f"- **Link:** {item['url']}",
        ])
        if item.get("summary"):
            report.extend(["", item["summary"][:500]])
        report.append("")

    create_issue(
        f"CCCamp27 Watch: {len(items)} new finding(s) — {now}",
        "\n".join(report),
    )
    save_seen(seen | set(fresh))
    print(f"[result] Reported {len(items)} new item(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
