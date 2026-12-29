"""Offline readiness evaluation. Training is only reachable through an injected trainer."""

from collections import Counter
from collections.abc import Callable, Sequence
from typing import Any

from app.ml.config import ReadinessConfig
from app.ml.dataset import TrainingRecord
from app.ml.split import Split, ensure_no_leakage, leakage
from app.models.enums import FaultSeverity, FeedbackAuthor, FeedbackVerdict

Trainer = Callable[[Sequence[TrainingRecord], Sequence[TrainingRecord]], dict[str, Any]]

SEVERE = frozenset({FaultSeverity.HIGH, FaultSeverity.CRITICAL})


def _ratio(part: int, whole: int) -> float | None:
    return round(part / whole, 4) if whole else None


def _check(name: str, actual: float, required: float, *, maximum: bool = False) -> dict[str, Any]:
    passed = actual <= required if maximum else actual >= required
    return {
        "check": name,
        "actual": actual,
        "required": required,
        "comparison": "<=" if maximum else ">=",
        "passed": passed,
    }


def readiness_checks(split: Split, config: ReadinessConfig) -> list[dict[str, Any]]:
    records = (*split.train, *split.test)
    limits = config.thresholds
    faults = Counter(r.confirmed_fault_id for r in records)
    mechanics = {m for r in records for m in r.mechanic_refs}
    share = max(faults.values()) / len(records) if records else 1.0
    return [
        _check("min_records", len(records), limits.min_records),
        _check("min_fault_classes", len(faults), limits.min_fault_classes),
        _check(
            "min_records_per_fault",
            min(faults.values(), default=0),
            limits.min_records_per_fault,
        ),
        _check("min_vehicles", len({r.vehicle_ref for r in records}), limits.min_vehicles),
        _check("min_mechanics", len(mechanics), limits.min_mechanics),
        _check("min_variants", len({r.variant.variant_key for r in records}), limits.min_variants),
        _check("min_test_records", len(split.test), limits.min_test_records),
        _check("min_train_records", len(split.train), 1),
        _check("max_fault_share", round(share, 4), limits.max_fault_share, maximum=True),
    ]


def baseline_metrics(records: Sequence[TrainingRecord]) -> dict[str, Any]:
    """How the recorded rule-engine suggestions compare with verified labels."""
    evaluated = [r for r in records if r.baseline is not None]
    top1 = top3 = severe = severe_missed = 0
    mechanic_votes = mechanic_rejections = 0
    for record in evaluated:
        if record.baseline is None:
            continue
        ranked = sorted(record.baseline.suggestions, key=lambda s: s.rank)
        ids = [s.fault_id for s in ranked]
        top1 += ids[:1] == [record.confirmed_fault_id]
        hit = record.confirmed_fault_id in ids[:3]
        top3 += hit
        if record.fault_severity in SEVERE:
            severe += 1
            severe_missed += not hit
        for suggestion in ranked:
            vote = suggestion.feedback.get(FeedbackAuthor.MECHANIC)
            if vote is not None:
                mechanic_votes += 1
                mechanic_rejections += vote is FeedbackVerdict.INACCURATE
    return {
        "records": len(records),
        "records_with_suggestions": len(evaluated),
        "suggestion_coverage": _ratio(len(evaluated), len(records)),
        "top1_hit_rate": _ratio(top1, len(records)),
        "top3_hit_rate": _ratio(top3, len(records)),
        "severe_records": severe,
        "severe_missed_in_top3": severe_missed,
        "mechanic_rejection_rate": _ratio(mechanic_rejections, mechanic_votes),
        "engine_versions": sorted({r.baseline.engine_version for r in evaluated if r.baseline}),
    }


def evaluate(
    split: Split,
    config: ReadinessConfig,
    *,
    trainer: Trainer | None = None,
    export_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    by_branch = config.split.group_by_branch
    ensure_no_leakage(split.train, split.test, by_branch=by_branch)
    records = (*split.train, *split.test)
    checks = readiness_checks(split, config)
    failed = [c["check"] for c in checks if not c["passed"]]
    faults = Counter(str(r.confirmed_fault_id) for r in records)
    report: dict[str, Any] = {
        "config_version": config.version,
        "status": "insufficient_data" if failed else "ready",
        "training_performed": False,
        "message": (
            "Eğitim yapılmadı: veri hazırlık eşikleri sağlanmadı."
            if failed
            else "Veri eşikleri sağlandı. Bu sürümde model eğitimi yapılmaz."
        ),
        "failed_checks": failed,
        "checks": checks,
        "dataset": {
            "records": len(records),
            "train_records": len(split.train),
            "test_records": len(split.test),
            "independent_groups": split.groups,
            "synthetic_records": sum(r.is_synthetic for r in records),
            "fault_distribution": dict(faults.most_common()),
            "triage_distribution": dict(Counter(r.triage_level.value for r in records)),
            "labeler_distribution": dict(Counter(r.labeler_kind.value for r in records)),
            "leakage": leakage(split.train, split.test, by_branch=by_branch),
        },
        "baseline": {
            "all": baseline_metrics(records),
            "test": baseline_metrics(split.test),
        },
    }
    if export_summary is not None:
        report["export"] = export_summary
    if not failed and trainer is not None:
        report["model_metrics"] = trainer(split.train, split.test)
        report["training_performed"] = True
        report["message"] = "Eğitim ve offline değerlendirme tamamlandı."
    return report
