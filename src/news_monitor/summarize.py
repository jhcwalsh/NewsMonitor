from __future__ import annotations

from .models import Article, Topic


def summarize_article(article: Article, topic: Topic) -> str:
    summary_text = article.summary.strip()
    if _is_low_value_summary(summary_text):
        summary_text = ""

    text = (article.enriched_text or "").strip() or summary_text or article.title.strip()
    if not text:
        return f"Potentially relevant {article.source_name} item for {topic.name}."

    normalized = text.replace(";", ". ").replace("!", ". ").replace("?", ". ")
    sentences = [segment.strip() for segment in normalized.split(".") if segment.strip()]
    fragments = sentences if sentences else [text]

    # Aim for enough content to fill roughly four rendered lines in the digest card.
    assembled: list[str] = []
    character_target = 420
    for fragment in fragments:
        cleaned = " ".join(fragment.split())
        if cleaned:
            assembled.append(cleaned)
        if len(". ".join(assembled)) >= character_target:
            break

    compact = ". ".join(assembled).strip()
    if compact and not compact.endswith("."):
        compact += "."

    if len(compact) < 260 and not article.enriched_text:
        fallback = _build_fallback_context(article, topic)
        if fallback and fallback not in compact:
            compact = f"{compact} {fallback}".strip()

    if len(compact) > 560:
        compact = compact[:557].rstrip() + "..."
    return compact


def _build_fallback_context(article: Article, topic: Topic) -> str:
    source = f"Source: {article.source_name}."
    focus = f"Matched topic: {topic.name}."
    author = f"Commentator: {article.author}." if article.author else ""
    timing = f"Published: {article.published.strftime('%Y-%m-%d')}."
    return " ".join(part for part in [source, focus, author, timing] if part)


def _is_low_value_summary(text: str) -> bool:
    lowered = text.lower()
    boilerplate_markers = [
        "comprehensive up-to-date news coverage",
        "aggregated from sources all over the world by google news",
        "google news",
    ]
    return any(marker in lowered for marker in boilerplate_markers)
