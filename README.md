# CCCamp27 Watch

A GitHub Actions project that watches public information about **Chaos Communication Camp 2027** and reports newly discovered posts as GitHub Issues.

## Sources

- Official [CCC Event Blog](https://events.ccc.de/) Atom feed.
- Additional RSS/Atom feeds in `config/feeds.json`.
- Public DuckDuckGo HTML search for phrases such as `CCCamp27` and `Chaos Communication Camp 2027`.

The official blog is the primary source. Community posts are leads, not confirmed official announcements.

## Operation

- Daily scan at 09:00 UTC; can also be started manually from **Actions → CCCamp27 Watch → Run workflow**.
- Feed and search results are keyword-filtered and deduplicated by URL.
- New findings are grouped into one GitHub Issue per scan.
- Seen URLs are saved in `data/seen.json` and committed by the workflow.
- No API keys are required. Public search pages may occasionally rate-limit or change format.

## Setup

1. Ensure Actions are enabled for this repository.
2. Open **Actions → CCCamp27 Watch**.
3. Select **Run workflow** for an initial scan.

The workflow uses the automatically provided `GITHUB_TOKEN`, with repository contents and issue permissions only.

## Configuration

- `config/settings.json`: search phrases, request timeout, maximum results and age limit.
- `config/feeds.json`: RSS/Atom feeds to monitor.
- `data/seen.json`: deduplication history.

## Early community signal

The 39C3 programme included a **Camp27 Family Village Kickoff** session:
https://events.ccc.de/congress/2025/hub/en/event/detail/camp27-family-village-kickoff

## Limitations

This is a lightweight public-web monitor, not a full social-media crawler. Private groups, logged-in posts and platforms that block automated access are not visible. Search results are best-effort; the feeds are more reliable. Findings include source links and excerpts, not AI-generated factual summaries.

## Licence

MIT. See [LICENSE](LICENSE).
