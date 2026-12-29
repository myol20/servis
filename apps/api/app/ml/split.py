"""Leakage-free train/test split over connected vehicle, case and mechanic groups."""

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass

from app.ml.config import SplitConfig
from app.ml.dataset import TrainingRecord


class LeakageError(RuntimeError):
    pass


@dataclass(frozen=True)
class Split:
    train: tuple[TrainingRecord, ...]
    test: tuple[TrainingRecord, ...]
    groups: int


def group_keys(record: TrainingRecord, *, by_branch: bool = False) -> dict[str, frozenset[str]]:
    keys = {
        "vehicle": frozenset({record.vehicle_ref}),
        "case": frozenset({record.case_ref}),
        "mechanic": frozenset(record.mechanic_refs),
        "owner": frozenset({record.owner_ref}),
    }
    if by_branch:
        keys["branch"] = frozenset(record.branch_refs)
    return keys


def connected_groups(
    records: Sequence[TrainingRecord], *, by_branch: bool = False
) -> list[list[TrainingRecord]]:
    parent: dict[str, str] = {}

    def find(key: str) -> str:
        parent.setdefault(key, key)
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    def keys_of(record: TrainingRecord) -> list[str]:
        return sorted(
            k for values in group_keys(record, by_branch=by_branch).values() for k in values
        )

    for record in records:
        first, *rest = keys_of(record)
        for other in rest:
            a, b = find(first), find(other)
            if a != b:
                parent[max(a, b)] = min(a, b)

    groups: dict[str, list[TrainingRecord]] = {}
    for record in records:
        groups.setdefault(find(keys_of(record)[0]), []).append(record)
    return [sorted(group, key=lambda r: r.case_ref) for _, group in sorted(groups.items())]


def leakage(
    train: Sequence[TrainingRecord], test: Sequence[TrainingRecord], *, by_branch: bool = False
) -> dict[str, int]:
    """Number of shared identifiers per dimension; only non-zero dimensions are returned."""

    def collect(records: Sequence[TrainingRecord]) -> dict[str, set[str]]:
        found: dict[str, set[str]] = {}
        for record in records:
            for name, values in group_keys(record, by_branch=by_branch).items():
                found.setdefault(name, set()).update(values)
        return found

    left, right = collect(train), collect(test)
    shared = {name: len(values & right.get(name, set())) for name, values in left.items()}
    return {name: count for name, count in shared.items() if count}


def ensure_no_leakage(
    train: Sequence[TrainingRecord], test: Sequence[TrainingRecord], *, by_branch: bool = False
) -> None:
    shared = leakage(train, test, by_branch=by_branch)
    if shared:
        raise LeakageError("train/test leakage: " + ", ".join(sorted(shared)))


def split_records(records: Sequence[TrainingRecord], config: SplitConfig) -> Split:
    groups = connected_groups(records, by_branch=config.group_by_branch)

    def order(group: list[TrainingRecord]) -> str:
        return hashlib.sha256(f"{config.seed}:{group[0].case_ref}".encode()).hexdigest()

    ordered = sorted(groups, key=order)
    target = max(1, round(len(records) * config.test_fraction))
    train: list[TrainingRecord] = []
    test: list[TrainingRecord] = []
    for index, group in enumerate(ordered):
        remaining = len(ordered) - index - 1
        # Keep at least one group for training.
        if len(test) < target and (train or remaining > 0):
            test.extend(group)
        else:
            train.extend(group)
    ensure_no_leakage(train, test, by_branch=config.group_by_branch)
    return Split(
        tuple(sorted(train, key=lambda r: r.case_ref)),
        tuple(sorted(test, key=lambda r: r.case_ref)),
        len(groups),
    )
