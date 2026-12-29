"""Loading and validation of the ML readiness configuration."""

from functools import lru_cache
from pathlib import Path
from typing import Annotated

import yaml
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "ml_readiness.yaml"

Count = Annotated[int, Field(ge=1)]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Thresholds(_Model):
    min_records: Count
    min_fault_classes: Annotated[int, Field(ge=2)]
    min_records_per_fault: Count
    min_vehicles: Count
    min_mechanics: Annotated[int, Field(ge=2)]
    min_variants: Count
    min_test_records: Count
    max_fault_share: Annotated[float, Field(gt=0, le=1)]


class SplitConfig(_Model):
    test_fraction: Annotated[float, Field(gt=0, lt=1)]
    seed: Annotated[str, StringConstraints(min_length=1, max_length=64)]
    group_by_branch: bool = False


class ExportConfig(_Model):
    mileage_bucket_km: Annotated[int, Field(ge=1000, le=100000)]


class ReadinessConfig(_Model):
    version: Annotated[str, StringConstraints(pattern=r"^[0-9A-Za-z._-]{1,20}$")]
    thresholds: Thresholds
    split: SplitConfig
    export: ExportConfig


def load_config(path: Path = CONFIG_PATH) -> ReadinessConfig:
    with path.open(encoding="utf-8") as handle:
        return ReadinessConfig.model_validate(yaml.safe_load(handle))


@lru_cache(maxsize=1)
def default_config() -> ReadinessConfig:
    return load_config()


def resolve_config(path: str | Path | None) -> ReadinessConfig:
    return load_config(Path(path)) if path else default_config()
