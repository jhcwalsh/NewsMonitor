# News Monitor

Local Python agent that builds a daily HTML digest for topic-focused news monitoring.

## Initial capabilities

- Daily digest for `Private Credit`
- Year-to-date digest command for the same topic
- Source adapters for Financial Times and Bloomberg via configurable feeds
- LinkedIn watchlist support via a pluggable importer
- Deduplication, explainable importance scoring, and brief summaries
- HTML output to `C:\news-monitor`
- SQLite state to avoid repeated delivery of the same items

## Why LinkedIn is handled differently

LinkedIn does not provide a simple public RSS path for personal posts, and scraping it directly is brittle and can violate platform terms. This project therefore uses a source adapter boundary:

- `rss_search` sources work immediately for news feeds/search feeds
- `linkedin_manual` sources can ingest exported or manually captured items
- a future official or approved provider integration can be added without changing the rest of the pipeline

For Mohamed El-Erian, the starter configuration includes a LinkedIn watcher entry so the topic and subject are present from day one, even though the ingestion mechanism is intentionally conservative.

## Quick start

1. Create a virtual environment and install the package:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
```

2. Run the digest generator:

```powershell
news-monitor run
```

3. Open the generated report in:

`C:\news-monitor\private-credit-digest.html`

To build the year-to-date version:

```powershell
news-monitor ytd
```

That report is written to:

`C:\news-monitor\private-credit-ytd-digest.html`

## Configuration

Edit `config\monitor.toml` to:

- add topics
- tune keyword lists
- add or remove sources
- scope sources to specific topics with `topic_ids`
- add LinkedIn subjects
- adjust output paths and score weights

Each `[[topics]]` entry now generates its own digest. If you configure multiple topics, `news-monitor run` writes one HTML file per topic.

Optional per-topic output names can be set directly on each topic:

```toml
[[topics]]
id = "private-credit"
name = "Private Credit"
query = "\"private credit\""
phrases = ["private credit"]
keywords = ["apollo"]
exclusions = ["personal loan"]
filename = "private-credit-digest.html"
ytd_filename = "private-credit-ytd-digest.html"
```

If `filename` and `ytd_filename` are omitted and you have multiple topics, the app defaults to `{topic.id}-digest.html` and `{topic.id}-ytd-digest.html`.

Sources can be global or topic-specific. If a source includes `topic_ids`, it only feeds those digests:

```toml
[[sources]]
id = "techcrunch-google-news"
type = "rss_search"
name = "TechCrunch"
url_template = "https://news.google.com/rss/search?q={query}+site:techcrunch.com&hl=en-US&gl=US&ceid=US:en"
topic_ids = ["ai-asset-management"]
```

To generate only one configured topic:

```powershell
news-monitor run --topic private-credit
news-monitor ytd --topic private-credit
```

## Scheduling

Use Windows Task Scheduler to run the command daily. Example action:

- Program/script: `powershell.exe`
- Add arguments: `-ExecutionPolicy Bypass -File "C:\Users\james\PycharmProjects\News monitor\scripts\run_digest.ps1"`
- Start in: `C:\Users\james\PycharmProjects\News monitor`

## LinkedIn ingestion options

The project currently supports manual JSON ingestion for LinkedIn items. Place records in `data\linkedin_posts.json` using this shape:

```json
[
  {
    "author": "Mohamed El-Erian",
    "title": "Private credit has become a structural theme",
    "url": "https://www.linkedin.com/feed/update/example",
    "published": "2026-03-14T08:30:00Z",
    "summary": "Commentary on private credit growth and risks."
  }
]
```

That file is optional. If present, matching items are included in the digest.
