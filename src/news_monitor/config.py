from __future__ import annotations

from pathlib import Path
import tomllib

from .models import AppConfig, DatabaseConfig, DefaultsConfig, OutputConfig, ScoringConfig, SourceConfig, Topic


def load_config(path: str | Path) -> AppConfig:
    raw = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    return AppConfig(
        output=OutputConfig(**raw["output"]),
        database=DatabaseConfig(**raw["database"]),
        defaults=DefaultsConfig(**raw["defaults"]),
        scoring=ScoringConfig(**raw["scoring"]),
        topics=[Topic(**topic) for topic in raw["topics"]],
        sources=[SourceConfig(**source) for source in raw["sources"]],
    )
