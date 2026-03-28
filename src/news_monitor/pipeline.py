from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path

from .config import load_config
from .models import Article, Topic
from .ranking import rank_articles
from .render import render_digest
from .sources import build_source_adapter, enrich_article
from .storage import Storage
from .summarize import summarize_article


def run_all_pipelines(
    config_path: str | Path,
    *,
    days_back: int | None = None,
    mark_seen: bool = True,
    include_seen: bool = False,
    topic_id: str | None = None,
    ytd: bool = False,
) -> list[Path]:
    config = load_config(config_path)
    topics = _select_topics(config.topics, topic_id)
    if ytd:
        start_of_year = date.today().replace(month=1, day=1)
        days_back = max((date.today() - start_of_year).days + 1, 1)
        mark_seen = False
        include_seen = True

    generated_paths: list[Path] = []
    for topic in topics:
        output_filename = _resolve_output_filename(config, topic, ytd)
        generated_paths.append(
            run_pipeline(
                config_path,
                days_back=days_back,
                output_filename=output_filename,
                mark_seen=mark_seen,
                include_seen=include_seen,
                topic_id=topic.id,
            )
        )
    return generated_paths


def run_pipeline(
    config_path: str | Path,
    *,
    days_back: int | None = None,
    output_filename: str | None = None,
    mark_seen: bool = True,
    include_seen: bool = False,
    topic_id: str | None = None,
) -> Path:
    config = load_config(config_path)
    topic = _select_topics(config.topics, topic_id)[0]
    storage = Storage(config.database.path)
    try:
        effective_days_back = days_back if days_back is not None else config.defaults.days_back
        fresh_articles = _collect_articles(config, topic, storage, effective_days_back, mark_seen, include_seen)
        ranked = rank_articles(fresh_articles, topic, config.scoring)[: config.defaults.max_digest_items]
        for article in ranked:
            enrich_article(article)
            article.summary = summarize_article(article, topic)
            if mark_seen:
                storage.mark_seen(article)
        target_filename = output_filename or _resolve_output_filename(config, topic, ytd=False)
        output_path = Path(config.output.directory) / target_filename
        return render_digest(output_path, topic, ranked, datetime.now(UTC))
    finally:
        storage.close()


def run_ytd_pipeline(config_path: str | Path) -> Path:
    return run_all_pipelines(config_path, ytd=True)[0]


def _collect_articles(
    config,
    topic: Topic,
    storage: Storage,
    days_back: int,
    mark_seen: bool,
    include_seen: bool,
) -> list[Article]:
    articles: list[Article] = []
    for source in config.sources:
        if not _source_applies_to_topic(source, topic):
            continue
        adapter = build_source_adapter(source.type)
        try:
            fetched = adapter.fetch(source, topic, days_back, config.defaults.max_items_per_source)
        except Exception as exc:
            print(f"Skipping source {source.name} ({source.id}): {exc}")
            continue
        for article in fetched:
            already_seen = storage.is_seen(topic.id, article.url)
            if _should_include(article, topic) and (include_seen or not mark_seen or not already_seen):
                articles.append(article)
    return _dedupe_articles(articles)


def _should_include(article: Article, topic: Topic) -> bool:
    text = article.raw_text.lower()
    if any(exclusion.lower() in text for exclusion in topic.exclusions):
        return False
    return any(phrase.lower() in text for phrase in topic.phrases) or any(keyword.lower() in text for keyword in topic.keywords)


def _dedupe_articles(articles: list[Article]) -> list[Article]:
    seen_keys: set[str] = set()
    deduped: list[Article] = []
    for article in sorted(articles, key=lambda item: item.published, reverse=True):
        key = f"{article.source_name}:{article.title.strip().lower()}"
        if key in seen_keys or article.url in seen_keys:
            continue
        seen_keys.add(key)
        seen_keys.add(article.url)
        deduped.append(article)
    return deduped


def _select_topics(topics: list[Topic], topic_id: str | None) -> list[Topic]:
    if topic_id is None:
        return topics
    matching_topics = [topic for topic in topics if topic.id == topic_id]
    if not matching_topics:
        available_topics = ", ".join(topic.id for topic in topics)
        raise ValueError(f"Unknown topic id '{topic_id}'. Available topics: {available_topics}")
    return matching_topics


def _resolve_output_filename(config, topic: Topic, ytd: bool) -> str:
    if ytd and topic.ytd_filename:
        return topic.ytd_filename
    if not ytd and topic.filename:
        return topic.filename
    if len(config.topics) == 1:
        return config.output.ytd_filename if ytd else config.output.filename
    suffix = "ytd-digest" if ytd else "digest"
    return f"{topic.id}-{suffix}.html"


def _source_applies_to_topic(source, topic: Topic) -> bool:
    if not source.topic_ids:
        return True
    return topic.id in source.topic_ids
