# CCCamp27 Watch

A GitHub Actions project that watches public information about **Chaos Communication Camp 2027** and reports newly discovered posts as GitHub Issues.

## Sources

- Official [CCC Event Blog](https://events.ccc.de/) Atom feed.
- Reddit search RSS feeds for `CCCamp27` and `Chaos Communication Camp 2027`.
- Public DuckDuckGo HTML search for general web results and indexed Mastodon/Reddit posts.
- Hacker News stories and comments via the public [Algolia HN Search API](https://hn.algolia.com/api).

The official blog is the primary source. Community posts are useful early signals, not confirmed official announcements.

## Operation

- Daily scan at 09:00 UTC; can also be started manually from **Actions → CCCamp27 Watch → Run workflow**.
- Results are filtered for Camp 2027 relevance and deduplicated by URL.
- New findings are grouped into one GitHub Issue per scan.
- Seen URLs are stored in `data/seen.json` and committed by the workflow.
- No API keys are required for these sources.

## Setup

1. Ensure Actions are enabled for this repository.
2. Open **Actions → CCCamp27 Watch**.
3. Select **Run workflow** for an initial scan.

The workflow uses the automatically provided `GITHUB_TOKEN`, with repository contents and issue permissions only.

## Configuration

- `config/settings.json`: search phrases, age limit, request timeout and result limits.
- `config/feeds.json`: RSS/Atom feeds to monitor.
- `data/seen.json`: deduplication history.

The default age window is two years so that early planning discussions are not missed. Search results are best-effort: search engines and social platforms can change formats or rate-limit automated requests.

## Early community signal

The 39C3 programme included a **Camp27 Family Village Kickoff** session, explicitly intended to lay groundwork for the 2027 camp:
https://events.ccc.de/congress/2025/hub/en/event/detail/camp27-family-village-kickoff

## Limitations

This is a lightweight public-web monitor, not a full social-media crawler. Private groups, logged-in posts and posts that are not publicly indexed will not be visible. Some platforms may block automated requests. Findings include source links and short excerpts; verify dates, prices, locations and claims at the original source.

## Licence

MIT. See [LICENSE](LICENSE).
