from __future__ import annotations

import math
import re
from datetime import UTC, datetime

from .models import Article, ScoringConfig, Topic


def rank_articles(articles: list[Article], topic: Topic, scoring: ScoringConfig) -> list[Article]:
    for article in articles:
        article.score, article.score_reasons = _score_article(article, topic, scoring)
    return sorted(articles, key=lambda item: (item.score, item.published), reverse=True)


def _score_article(article: Article, topic: Topic, scoring: ScoringConfig) -> tuple[float, list[str]]:
    text = article.raw_text.lower()
    score = scoring.source_weight.get(article.source_name, 0.35)
    reasons = [f"Base source weight: {score:.2f}"]

    phrase_hits = 0
    for phrase in topic.phrases:
        if phrase.lower() in text:
            phrase_hits += 1
    if phrase_hits:
        bonus = phrase_hits * scoring.keyword_hit_weight + scoring.exact_phrase_bonus
        score += bonus
        reasons.append(f"Topic phrase matches: +{bonus:.2f}")

    keyword_hits = sum(1 for keyword in topic.keywords if re.search(rf"\b{re.escape(keyword.lower())}\b", text))
    if keyword_hits:
        bonus = keyword_hits * scoring.keyword_hit_weight
        score += bonus
        reasons.append(f"Related keyword matches: +{bonus:.2f}")

    if article.author and "linkedin" in article.source_id and article.author.lower() == "mohamed el-erian":
        score += scoring.linkedin_person_bonus
        reasons.append(f"Priority commentator bonus: +{scoring.linkedin_person_bonus:.2f}")

    age_hours = max((datetime.now(UTC) - article.published).total_seconds() / 3600, 0.0)
    recency_multiplier = math.exp(-math.log(2) * age_hours / scoring.recency_half_life_hours)
    score *= 0.65 + 0.35 * recency_multiplier
    reasons.append(f"Recency multiplier applied: x{(0.65 + 0.35 * recency_multiplier):.2f}")

    return round(score, 4), reasons
