from __future__ import annotations

from html import escape
from datetime import datetime
from pathlib import Path

from .models import Article, Topic


def render_digest(output_path: str | Path, topic: Topic, articles: list[Article], generated_at: datetime) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for index, article in enumerate(articles, start=1):
        article_url = article.canonical_url or article.url
        rows.append(
            f"""
      <article>
        <div class="rankbox">
          <div class="rank">#{index}</div>
          <div class="score">Score {article.score:.2f}</div>
        </div>
        <div>
          <h2><a href="{escape(article_url, quote=True)}">{escape(article.title)}</a></h2>
          <div class="source">{escape(article.source_name)} | {article.published.strftime("%Y-%m-%d %H:%M UTC")}</div>
          <p class="summary">{escape(article.summary)}</p>
          <div class="reasons">{escape(" | ".join(article.score_reasons))}</div>
        </div>
      </article>
"""
        )
    article_markup = "".join(rows) if rows else '<div class="empty">No new matching items were found in this run.</div>'
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(topic.name)} Daily Digest</title>
  <style>
    :root {{
      --bg: #f3efe7;
      --paper: #fffdf8;
      --ink: #17202a;
      --muted: #5e6a72;
      --line: #d8cfbf;
      --accent: #0c5c56;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: Georgia, "Times New Roman", serif;
      color: var(--ink);
      background:
        radial-gradient(circle at top left, rgba(12, 92, 86, 0.10), transparent 30%),
        linear-gradient(180deg, #f7f1e6 0%, #efe7d9 100%);
      padding: 32px 18px;
    }}
    .wrap {{
      max-width: 980px;
      margin: 0 auto;
      background: var(--paper);
      border: 1px solid var(--line);
      box-shadow: 0 18px 60px rgba(30, 35, 40, 0.08);
    }}
    header {{
      padding: 28px 32px 22px;
      border-bottom: 1px solid var(--line);
      background: linear-gradient(135deg, rgba(12, 92, 86, 0.08), rgba(255, 253, 248, 0.95));
    }}
    h1 {{
      margin: 0 0 8px;
      font-size: 34px;
      line-height: 1.05;
      letter-spacing: -0.03em;
    }}
    .meta {{
      color: var(--muted);
      font-size: 14px;
    }}
    main {{ padding: 22px 24px 28px; }}
    .empty {{
      padding: 22px;
      border: 1px dashed var(--line);
      color: var(--muted);
      background: #fbf7ef;
    }}
    article {{
      padding: 20px 8px 20px;
      border-bottom: 1px solid var(--line);
      display: grid;
      grid-template-columns: 110px 1fr;
      gap: 18px;
    }}
    article:last-child {{ border-bottom: none; }}
    .rankbox {{
      display: flex;
      flex-direction: column;
      gap: 8px;
      align-items: flex-start;
    }}
    .rank {{
      display: inline-block;
      padding: 8px 10px;
      background: var(--accent);
      color: white;
      font-size: 13px;
      font-weight: bold;
      letter-spacing: 0.04em;
    }}
    .score {{
      color: var(--muted);
      font-size: 13px;
    }}
    h2 {{
      margin: 0 0 6px;
      font-size: 24px;
      line-height: 1.15;
    }}
    a {{ color: inherit; }}
    .source {{
      margin-bottom: 10px;
      color: var(--muted);
      font-size: 14px;
    }}
    .summary {{
      margin: 0 0 10px;
      font-size: 17px;
      line-height: 1.5;
      display: -webkit-box;
      -webkit-box-orient: vertical;
      -webkit-line-clamp: 4;
      overflow: hidden;
    }}
    .reasons {{
      color: var(--muted);
      font-size: 13px;
    }}
    @media (max-width: 720px) {{
      article {{
        grid-template-columns: 1fr;
        gap: 10px;
      }}
      h1 {{ font-size: 28px; }}
      h2 {{ font-size: 21px; }}
      main {{ padding: 16px; }}
      header {{ padding: 20px 16px; }}
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <h1>{escape(topic.name)} Daily Digest</h1>
      <div class="meta">Generated {generated_at.strftime("%Y-%m-%d %H:%M UTC")} | {len(articles)} new items</div>
    </header>
    <main>
{article_markup}
    </main>
  </div>
</body>
</html>
"""
    output_path.write_text(html, encoding="utf-8")
    return output_path
