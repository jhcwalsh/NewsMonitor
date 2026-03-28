from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(slots=True)
class Topic:
    id: str
    name: str
    query: str
    phrases: list[str]
    keywords: list[str]
    exclusions: list[str]
    filename: str | None = None
    ytd_filename: str | None = None


@dataclass(slots=True)
class SourceConfig:
    id: str
    type: str
    name: str
    url_template: str | None = None
    file: str | None = None
    subject: str | None = None
    topic_ids: list[str] | None = None


@dataclass(slots=True)
class OutputConfig:
    directory: str
    filename: str
    ytd_filename: str


@dataclass(slots=True)
class DatabaseConfig:
    path: str


@dataclass(slots=True)
class DefaultsConfig:
    days_back: int
    max_items_per_source: int
    max_digest_items: int


@dataclass(slots=True)
class ScoringConfig:
    source_weight: dict[str, float]
    recency_half_life_hours: int
    keyword_hit_weight: float
    exact_phrase_bonus: float
    linkedin_person_bonus: float


@dataclass(slots=True)
class AppConfig:
    output: OutputConfig
    database: DatabaseConfig
    defaults: DefaultsConfig
    scoring: ScoringConfig
    topics: list[Topic]
    sources: list[SourceConfig]


@dataclass(slots=True)
class Article:
    topic_id: str
    source_id: str
    source_name: str
    title: str
    url: str
    published: datetime
    summary: str
    raw_text: str
    author: str | None = None
    publisher_url: str | None = None
    enriched_text: str | None = None
    canonical_url: str | None = None
    score: float = 0.0
    score_reasons: list[str] = field(default_factory=list)
