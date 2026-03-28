from __future__ import annotations

import json
import re
from datetime import UTC, datetime, timedelta
from difflib import SequenceMatcher
from email.utils import parsedate_to_datetime
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from typing import Protocol
from urllib.parse import parse_qs, quote, unquote, urlparse
from urllib.request import Request, urlopen
from xml.etree import ElementTree

from .models import Article, SourceConfig, Topic


_SEARCH_CACHE: dict[tuple[str, str], list[tuple[str, str]]] = {}


class SourceAdapter(Protocol):
    def fetch(self, source: SourceConfig, topic: Topic, days_back: int, max_items: int) -> list[Article]:
        ...


class RssSearchSource:
    def __init__(self, timeout_seconds: int = 20) -> None:
        self.timeout_seconds = timeout_seconds

    def fetch(self, source: SourceConfig, topic: Topic, days_back: int, max_items: int) -> list[Article]:
        if not source.url_template:
            return []
        url = source.url_template.format(query=quote(topic.query))
        request = Request(url, headers={"User-Agent": "news-monitor/0.1"})
        with urlopen(request, timeout=self.timeout_seconds) as response:
            feed_xml = response.read()
        feed = ElementTree.fromstring(feed_xml)
        cutoff = datetime.now(UTC) - timedelta(days=days_back)
        articles: list[Article] = []
        for entry in feed.findall(".//item")[:max_items]:
            published = _entry_published(entry)
            if published < cutoff:
                continue
            title = _clean_feed_title((entry.findtext("title") or "").strip(), source.name)
            summary = _strip_html(entry.findtext("description") or "").strip()
            link = (entry.findtext("link") or "").strip()
            source_url = (entry.find("source").attrib.get("url", "") if entry.find("source") is not None else "").strip()
            raw_text = f"{title}\n{summary}"
            articles.append(
                Article(
                    topic_id=topic.id,
                    source_id=source.id,
                    source_name=source.name,
                    title=title,
                    url=link,
                    published=published,
                    summary=summary,
                    raw_text=raw_text,
                    publisher_url=source_url or None,
                )
            )
        return articles


class LinkedInManualSource:
    def fetch(self, source: SourceConfig, topic: Topic, days_back: int, max_items: int) -> list[Article]:
        if not source.file:
            return []
        file_path = Path(source.file)
        if not file_path.exists():
            return []
        records = json.loads(file_path.read_text(encoding="utf-8"))
        cutoff = datetime.now(UTC) - timedelta(days=days_back)
        articles: list[Article] = []
        for record in records[:max_items]:
            author = record.get("author", "")
            if source.subject and author.lower() != source.subject.lower():
                continue
            published = _parse_iso_datetime(record["published"])
            if published < cutoff:
                continue
            title = record.get("title", "").strip()
            summary = record.get("summary", "").strip()
            raw_text = f"{author}\n{title}\n{summary}"
            articles.append(
                Article(
                    topic_id=topic.id,
                    source_id=source.id,
                    source_name=source.name,
                    title=title or f"{author} LinkedIn post",
                    url=record["url"],
                    published=published,
                    summary=summary,
                    raw_text=raw_text,
                    author=author,
                )
            )
        return articles


def build_source_adapter(source_type: str) -> SourceAdapter:
    if source_type == "rss_search":
        return RssSearchSource()
    if source_type == "linkedin_manual":
        return LinkedInManualSource()
    raise ValueError(f"Unsupported source type: {source_type}")


def enrich_article(article: Article, timeout_seconds: int = 20) -> Article:
    target_url = _resolve_article_url(article, timeout_seconds=timeout_seconds)
    if "news.google.com/rss/articles/" in target_url:
        return article
    try:
        request = Request(target_url, headers={"User-Agent": "news-monitor/0.1"})
        with urlopen(request, timeout=timeout_seconds) as response:
            final_url = response.geturl()
            content_type = response.headers.get("Content-Type", "")
            if "text/html" not in content_type:
                if target_url != article.url:
                    article.canonical_url = target_url
                return article
            html = response.read().decode("utf-8", errors="ignore")
    except Exception:
        return article

    parser = _ArticleHtmlExtractor()
    parser.feed(html)
    parts: list[str] = []
    meta_description = _clean_extracted_text(parser.meta_description)
    paragraphs = [_clean_extracted_text(p) for p in parser.paragraphs]
    paragraphs = [p for p in paragraphs if len(p) > 60]

    if meta_description:
        parts.append(meta_description)
    for paragraph in paragraphs[:3]:
        if paragraph not in parts:
            parts.append(paragraph)
        if len(" ".join(parts)) >= 700:
            break

    enriched_text = " ".join(parts).strip()
    resolved_url = final_url or target_url
    if enriched_text:
        article.enriched_text = enriched_text
        article.canonical_url = resolved_url
        article.raw_text = "\n".join(
            segment for segment in [article.title, article.summary, enriched_text] if segment
        )
    elif resolved_url and resolved_url != article.url:
        article.canonical_url = resolved_url
    return article


def _entry_published(entry: ElementTree.Element) -> datetime:
    if entry.findtext("pubDate"):
        return parsedate_to_datetime(entry.findtext("pubDate")).astimezone(UTC)
    if entry.findtext("updated"):
        return _parse_iso_datetime(entry.findtext("updated"))
    return datetime.now(UTC)


def _strip_html(text: str) -> str:
    parser = _TextExtractor()
    parser.feed(text)
    return " ".join(parser.chunks)


def _parse_iso_datetime(value: str) -> datetime:
    normalized = value.replace("Z", "+00:00")
    return datetime.fromisoformat(normalized).astimezone(UTC)


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.chunks: list[str] = []

    def handle_data(self, data: str) -> None:
        stripped = data.strip()
        if stripped:
            self.chunks.append(stripped)


class _ArticleHtmlExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_paragraph = False
        self.current_paragraph: list[str] = []
        self.paragraphs: list[str] = []
        self.meta_description = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {key.lower(): (value or "") for key, value in attrs}
        if tag.lower() == "p":
            self.in_paragraph = True
            self.current_paragraph = []
        if tag.lower() == "meta":
            name = attr_map.get("name", "").lower()
            prop = attr_map.get("property", "").lower()
            if name == "description" or prop == "og:description":
                content = attr_map.get("content", "").strip()
                if content and len(content) > len(self.meta_description):
                    self.meta_description = content

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "p" and self.in_paragraph:
            paragraph = " ".join(self.current_paragraph).strip()
            if paragraph:
                self.paragraphs.append(paragraph)
            self.in_paragraph = False
            self.current_paragraph = []

    def handle_data(self, data: str) -> None:
        if self.in_paragraph:
            stripped = data.strip()
            if stripped:
                self.current_paragraph.append(stripped)


def _clean_extracted_text(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", text or "").strip()
    cleaned = cleaned.replace(" .", ".").replace(" ,", ",")
    return cleaned


def _clean_feed_title(title: str, source_name: str) -> str:
    suffix = f" - {source_name}"
    if title.endswith(suffix):
        return title[: -len(suffix)].strip()
    return title


def _resolve_article_url(article: Article, timeout_seconds: int) -> str:
    if "news.google.com/rss/articles/" not in article.url:
        return article.canonical_url or article.url
    resolved_url = _search_for_publisher_article(article, timeout_seconds=timeout_seconds)
    if resolved_url:
        article.canonical_url = resolved_url
        return resolved_url
    return article.url


def _search_for_publisher_article(article: Article, timeout_seconds: int) -> str | None:
    publisher_domain = _publisher_domain(article.publisher_url)
    if not publisher_domain:
        return None
    best_url = None
    best_score = 0.0
    queries = _build_search_queries(article, publisher_domain)
    backends = ("duckduckgo", "bing_rss")
    for query in queries:
        for backend in backends:
            for result_title, result_url in _search_backend(backend, query, timeout_seconds):
                parsed = urlparse(result_url)
                if not _domain_matches(parsed.netloc, publisher_domain):
                    continue
                score = _title_match_score(article.title, result_title)
                if score > best_score:
                    best_score = score
                    best_url = result_url
            if best_score >= 0.62:
                return best_url
    return best_url if best_score >= 0.38 else None


def _publisher_domain(url: str | None) -> str | None:
    if not url:
        return None
    hostname = urlparse(url).netloc.lower()
    if hostname.startswith("www."):
        hostname = hostname[4:]
    return hostname or None


def _domain_matches(candidate_host: str, publisher_domain: str) -> bool:
    host = candidate_host.lower()
    if host.startswith("www."):
        host = host[4:]
    return host == publisher_domain or host.endswith(f".{publisher_domain}")


def _unwrap_duckduckgo_url(candidate: str) -> str | None:
    href = unescape(candidate)
    parsed = urlparse(href)
    if not parsed.netloc:
        parsed = urlparse(f"https:{href}")
    if "duckduckgo.com" not in parsed.netloc:
        return href
    target = parse_qs(parsed.query).get("uddg", [])
    if not target:
        return None
    return unquote(target[0])


def _search_query_terms(title: str, max_words: int = 10) -> str:
    words = re.findall(r"[a-z0-9]+", title.lower())
    stop_words = {"the", "and", "for", "with", "from", "that", "this", "into", "over", "under", "since"}
    filtered = [word for word in words if len(word) > 2 and word not in stop_words]
    return " ".join(filtered[:max_words]) or title


def _build_search_queries(article: Article, publisher_domain: str) -> list[str]:
    topic_terms = _search_query_terms(article.title)
    short_terms = _search_query_terms(article.title, max_words=7)
    source_terms = article.source_name.lower()
    queries: list[str] = []
    if article.source_name in {"Bloomberg", "Reuters"}:
        queries.append(f"{short_terms} {source_terms}")
        queries.append(f"{topic_terms} site:{publisher_domain}")
    else:
        queries.append(f"{topic_terms} site:{publisher_domain}")
        queries.append(f"{short_terms} {source_terms}")
    deduped: list[str] = []
    seen: set[str] = set()
    for query in queries:
        normalized = query.strip()
        if normalized and normalized not in seen:
            deduped.append(normalized)
            seen.add(normalized)
    return deduped


def _search_backend(backend: str, query: str, timeout_seconds: int) -> list[tuple[str, str]]:
    cache_key = (backend, query)
    if cache_key in _SEARCH_CACHE:
        return _SEARCH_CACHE[cache_key]
    if backend == "duckduckgo":
        results = _search_duckduckgo(query, timeout_seconds)
    elif backend == "bing_rss":
        results = _search_bing_rss(query, timeout_seconds)
    else:
        results = []
    _SEARCH_CACHE[cache_key] = results
    return results


def _search_duckduckgo(query: str, timeout_seconds: int) -> list[tuple[str, str]]:
    search_url = f"https://duckduckgo.com/html/?q={quote(query)}"
    try:
        request = Request(search_url, headers={"User-Agent": "Mozilla/5.0"})
        with urlopen(request, timeout=timeout_seconds) as response:
            html = response.read().decode("utf-8", errors="ignore")
    except Exception:
        return []

    results: list[tuple[str, str]] = []
    for href, title in re.findall(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', html):
        resolved = _unwrap_duckduckgo_url(href)
        if not resolved:
            continue
        clean_title = re.sub(r"<.*?>", "", unescape(title)).strip()
        results.append((clean_title, resolved))
    return results


def _search_bing_rss(query: str, timeout_seconds: int) -> list[tuple[str, str]]:
    search_url = f"https://www.bing.com/search?format=rss&q={quote(query)}"
    try:
        request = Request(search_url, headers={"User-Agent": "Mozilla/5.0"})
        with urlopen(request, timeout=timeout_seconds) as response:
            xml = response.read()
    except Exception:
        return []

    try:
        root = ElementTree.fromstring(xml)
    except ElementTree.ParseError:
        return []

    results: list[tuple[str, str]] = []
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        if title and link:
            results.append((title, link))
    return results


def _title_match_score(expected_title: str, result_title: str) -> float:
    expected_words = set(re.findall(r"[a-z0-9]+", expected_title.lower()))
    result_words = set(re.findall(r"[a-z0-9]+", result_title.lower()))
    if not expected_words or not result_words:
        return 0.0
    overlap = len(expected_words & result_words) / len(expected_words)
    sequence = SequenceMatcher(None, expected_title.lower(), result_title.lower()).ratio()
    return max(overlap, sequence)
