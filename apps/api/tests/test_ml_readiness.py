import json
import re
import uuid
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import SecretStr, ValidationError
from sqlalchemy import select

from app.core.config import Settings
from app.ml import cli
from app.ml.config import CONFIG_PATH, ReadinessConfig, default_config, load_config
from app.ml.dataset import TrainingRecord
from app.ml.evaluation import evaluate
from app.ml.export import DatasetExporter, read_jsonl
from app.ml.privacy import KnownIdentifiers, PrivacyError, Pseudonymizer, scan
from app.ml.split import LeakageError, Split, ensure_no_leakage, leakage, split_records
from app.models import Consent, DiagnosticCase, LabelRecord, ServiceBranch, User, Vehicle
from app.models.base import utcnow
from app.models.geo import GeoPoint
from app.repositories.feedback import ML_POLICY_VERSION, ML_PURPOSE
from tests.case_helpers import CASES
from tests.feedback_helpers import CONSENT, Scenario, grant, scenario
from tests.helpers import audit_entries, db_session
from tests.test_mechanic import World
from tests.test_mechanic import world as world

SALT = "s" * 40
VIN = "SNTETKTEST0001234"
PLATE = "34ABC123"
PHONE = "05321234567"
NAME = "Zeynep Denemeci"


def _settings(world: World) -> Settings:
    settings: Settings = world.app.state.settings
    return settings.model_copy(update={"ml_export_salt": SecretStr(SALT)})


def _export(world: World, output: Path, config: ReadinessConfig | None = None) -> dict[str, Any]:
    with db_session(world.engine) as db:
        return cli.run_export(db, _settings(world), config or default_config(), output)


def _config(tmp_path: Path, **thresholds: Any) -> ReadinessConfig:
    raw = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    raw["thresholds"].update(thresholds)
    path = tmp_path / "readiness.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    return load_config(path)


def _record(
    case: str,
    vehicle: str,
    mechanic: str | Sequence[str],
    *,
    owner: str | None = None,
    fault: int = 0,
    branch: str = "b",
) -> TrainingRecord:
    ref = Pseudonymizer(SALT).ref
    mechanics = [mechanic] if isinstance(mechanic, str) else list(mechanic)
    fault_id = uuid.UUID(int=fault + 1)
    return TrainingRecord.model_validate(
        {
            "case_ref": ref("case", case),
            "vehicle_ref": ref("vehicle", vehicle),
            "owner_ref": ref("owner", owner or vehicle),
            "mechanic_refs": [ref("mechanic", m) for m in mechanics],
            "branch_refs": [ref("branch", branch)],
            "labeler_ref": ref("labeler", mechanics[0]),
            "labeler_kind": "mechanic",
            "consent_policy_version": ML_POLICY_VERSION,
            "variant": {
                "variant_key": f"variant_{fault}",
                "make": "Sentetik Marka A",
                "model": "Model 1",
                "model_year": 2020,
                "generation": None,
                "body_type": None,
                "engine_code": "SNT-100",
                "engine_displacement": 1400,
                "fuel_type": "petrol",
                "transmission": "manual",
                "market": "TR",
            },
            "mileage_bucket_km": 50000,
            "triage_level": "normal",
            "symptoms": [
                {"code": "ac_not_working", "severity": "low", "when": None, "onset": None}
            ],
            "warning_lights": [],
            "verification_method": "diagnostic_test",
            "parts_count": 0,
            "confirmed_fault_id": fault_id,
            "fault_revision": 1,
            "fault_severity": "high",
            "is_synthetic": True,
            "baseline": {
                "engine_version": "1.0.0+1.0.12345678",
                "kb_version": "kb-000001",
                "suggestions": [
                    {
                        "fault_id": fault_id,
                        "rank": 1,
                        "confidence_band": "medium",
                        "feedback": {"mechanic": "inaccurate"},
                    }
                ],
            },
        }
    )


def _personalize(case: Scenario) -> None:
    world = case.world
    cipher = world.app.state.field_cipher
    with db_session(world.engine) as db:
        owner = db.get(User, world.owner_id)
        row = db.get(DiagnosticCase, uuid.UUID(world.case_id))
        branch = db.get(ServiceBranch, world.branch)
        assert owner is not None and row is not None and branch is not None
        vehicle = db.get(Vehicle, row.vehicle_id)
        assert vehicle is not None
        owner.name, owner.phone = NAME, PHONE
        vehicle.vin_encrypted = cipher.encrypt(VIN, f"vehicle:{vehicle.id}:vin")
        vehicle.plate_encrypted = cipher.encrypt(PLATE, f"vehicle:{vehicle.id}:plate")
        vehicle.nickname = "Kırmızı Şimşek"
        row.description = f"{NAME} {PHONE} {VIN} {PLATE} 41.0082, 28.9784"
        branch.location_geography = GeoPoint(41.0082, 28.9784)
        db.commit()


def test_export_excludes_missing_and_withdrawn_consent(world: World, tmp_path: Path) -> None:
    case = scenario(world)
    case.verified_label()

    first = _export(world, tmp_path / "one")
    assert first["export"]["exported"] == 1
    assert len(read_jsonl(tmp_path / "one" / "dataset.jsonl")) == 1

    assert world.owner.delete(CONSENT).status_code == 204
    second = _export(world, tmp_path / "two")
    assert second["export"]["exported"] == 0
    assert second["export"]["exclusions"] == {"no_ml_consent": 1}
    assert read_jsonl(tmp_path / "two" / "dataset.jsonl") == []

    with db_session(world.engine) as db:
        for row in db.scalars(select(Consent).where(Consent.purpose == ML_PURPOSE)):
            db.delete(row)
        db.commit()
    third = _export(world, tmp_path / "three")
    assert third["export"]["exported"] == 0

    with db_session(world.engine) as db:
        db.add(Consent(user_id=world.owner_id, purpose=ML_PURPOSE, policy_version="old"))
        db.commit()
    assert _export(world, tmp_path / "four")["export"]["exported"] == 0

    entries = audit_entries(world.engine, "ml.dataset_exported")
    assert len(entries) == 4
    assert sorted(e.metadata_json["exported"] for e in entries) == [0, 0, 0, 1]


def test_export_contains_no_personal_data(world: World, tmp_path: Path) -> None:
    case = scenario(world, diagnosis_summary=f"SENTETİK {NAME} {PHONE} {VIN}")
    _personalize(case)
    suggestion_id = case.suggestion()
    world.owner.post(
        f"{case.suggestions_url}/{suggestion_id}/feedback", json={"verdict": "accurate"}
    )
    case.verified_label()

    output = tmp_path / "export"
    report = _export(world, output)
    assert report["export"]["exported"] == 1
    assert report["baseline"]["all"]["top3_hit_rate"] == 1.0

    [record] = read_jsonl(output / "dataset.jsonl")
    payload = json.loads((output / "dataset.jsonl").read_text(encoding="utf-8"))
    assert scan(payload) == set()
    assert record.case_ref == Pseudonymizer(SALT).ref("case", world.case_id)
    assert record.case_ref != Pseudonymizer("t" * 40).ref("case", world.case_id)
    assert record.mileage_bucket_km == 50000

    with db_session(world.engine) as db:
        row = db.get(DiagnosticCase, uuid.UUID(world.case_id))
        branch = db.get(ServiceBranch, world.branch)
        assert row is not None and branch is not None
        forbidden = [
            NAME,
            PHONE,
            VIN,
            PLATE,
            "sahip@example.com",
            "usta@example.com",
            "Kırmızı Şimşek",
            "41.0082",
            "28.9784",
            branch.name,
            branch.city,
            branch.district,
            world.case_id,
            str(world.owner_id),
            str(row.vehicle_id),
        ]
    text = "\n".join(path.read_text(encoding="utf-8") for path in output.iterdir())
    for value in forbidden:
        assert value not in text, value
    assert not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text)
    assert not re.search(r"\b[A-HJ-NPR-Z0-9]{17}\b", text)
    assert not re.search(r"-?\d{1,3}\.\d{3,}\s*,\s*-?\d{1,3}\.\d{3,}", text)
    assert not re.search(r"(?<!\d)0?5\d{9}(?!\d)", text)


def test_export_drops_records_matching_known_identifiers(world: World, tmp_path: Path) -> None:
    case = scenario(world)
    case.verified_label()
    with db_session(world.engine) as db:
        owner = db.get(User, world.owner_id)
        assert owner is not None
        owner.name = "Model 1"
        db.commit()
    report = _export(world, tmp_path / "out")
    assert report["export"]["exclusions"] == {"personal_data_match": 1}


def test_unverified_label_is_not_exported(world: World, tmp_path: Path) -> None:
    case = scenario(world)
    grant(world.owner)
    case.confirm()
    case.mechanic_label()
    report = _export(world, tmp_path / "out")
    assert report["export"]["exclusions"] == {"label_not_verified": 1}


def test_owner_authored_label_is_rejected_by_gate(world: World, tmp_path: Path) -> None:
    case = scenario(world)
    case.verified_label()
    with db_session(world.engine) as db:
        label = db.scalars(select(LabelRecord)).one()
        label.labeled_by_user_id = world.owner_id
        label.reviewed_at = utcnow()
        db.commit()
    report = _export(world, tmp_path / "out")
    assert report["export"]["exclusions"] == {"labeler_not_eligible": 1}


def test_export_requires_salt_and_empty_output(world: World, tmp_path: Path) -> None:
    with db_session(world.engine) as db:
        with pytest.raises(ValueError, match="ML_EXPORT_SALT"):
            DatasetExporter(db, world.app.state.settings, default_config())
        (tmp_path / "taken").write_text("x", encoding="utf-8")
        with pytest.raises(FileExistsError):
            cli.run_export(db, _settings(world), default_config(), tmp_path)


def test_case_deletion_removes_labels(world: World) -> None:
    case = scenario(world)
    case.verified_label()
    assert world.owner.delete(f"{CASES}/{world.case_id}").status_code == 204
    with db_session(world.engine) as db:
        assert db.scalars(select(LabelRecord)).all() == []


@pytest.mark.parametrize(
    ("value", "kind"),
    [
        ({"note": "kisi@example.com"}, "email"),
        ({"note": "0532 123 45 67"}, "phone"),
        ({"note": VIN}, "vin"),
        ({"note": "34 ABC 123"}, "plate"),
        ({"note": "41.0082, 28.9784"}, "location"),
        ({"latitude": 41.0}, "forbidden_field"),
        ({"name": "x"}, "forbidden_field"),
        ({"city": "x"}, "forbidden_field"),
    ],
)
def test_privacy_scanner_detects_patterns(value: dict[str, Any], kind: str) -> None:
    assert kind in scan(value)


def test_known_identifier_scan_ignores_formatting() -> None:
    known = KnownIdentifiers([PLATE])
    assert known.found_in("araç 34 abc 123")
    assert not known.found_in("SNT-100")


def test_dataset_schema_rejects_extra_fields() -> None:
    payload = _record("c", "v", "m").model_dump(mode="json")
    with pytest.raises(ValidationError):
        TrainingRecord.model_validate({**payload, "email": "a@example.com"})


def test_split_has_no_leakage() -> None:
    records = []
    for i in range(60):
        mechanic = f"m{i % 12}"
        # Vehicles visited by two mechanics chain those groups together.
        vehicle = f"v{i % 30}"
        records.append(_record(f"c{i}", vehicle, mechanic, fault=i % 4))
    records.append(_record("c-multi", "v-x", ["m0", "m1"]))
    records.append(_record("c0", "v0", "m0"))

    split = split_records(records, default_config().split)
    assert split.train and split.test
    assert len(split.train) + len(split.test) == len(records)
    for attr in ("vehicle_ref", "case_ref", "owner_ref"):
        left = {getattr(r, attr) for r in split.train}
        right = {getattr(r, attr) for r in split.test}
        assert left & right == set()
    left_m = {m for r in split.train for m in r.mechanic_refs}
    right_m = {m for r in split.test for m in r.mechanic_refs}
    assert left_m & right_m == set()
    assert leakage(split.train, split.test) == {}
    assert split_records(list(reversed(records)), default_config().split) == split


@pytest.mark.parametrize("dimension", ["vehicle", "case", "mechanic"])
def test_leakage_check_rejects_overlap(dimension: str) -> None:
    a = _record("c1", "v1", "m1", owner="o1")
    b = {
        "vehicle": _record("c2", "v1", "m2", owner="o2"),
        "case": _record("c1", "v2", "m2", owner="o2"),
        "mechanic": _record("c2", "v2", "m1", owner="o2"),
    }[dimension]
    with pytest.raises(LeakageError, match=dimension):
        ensure_no_leakage([a], [b])
    with pytest.raises(LeakageError):
        evaluate(Split((a,), (b,), 2), default_config())


def test_branch_grouping_is_optional() -> None:
    records = [_record(f"c{i}", f"v{i}", f"m{i}", branch=f"b{i % 2}") for i in range(10)]
    config = default_config().split.model_copy(update={"group_by_branch": True})
    split = split_records(records, config)
    assert split.groups == 2
    assert leakage(split.train, split.test, by_branch=True) == {}


def test_insufficient_data_skips_training_and_reports(tmp_path: Path) -> None:
    calls: list[int] = []

    def trainer(train: Sequence[TrainingRecord], test: Sequence[TrainingRecord]) -> dict[str, Any]:
        calls.append(len(train))
        return {}

    records = [_record(f"c{i}", f"v{i}", f"m{i}", fault=i % 2) for i in range(10)]
    config = _config(tmp_path, min_records=11)
    report = evaluate(split_records(records, config.split), config, trainer=trainer)
    assert calls == []
    assert report["status"] == "insufficient_data"
    assert report["training_performed"] is False
    assert report["message"].startswith("Eğitim yapılmadı")
    check = next(c for c in report["checks"] if c["check"] == "min_records")
    assert check == {
        "check": "min_records",
        "actual": 10,
        "required": 11,
        "comparison": ">=",
        "passed": False,
    }

    empty = evaluate(split_records([], config.split), config, trainer=trainer)
    assert empty["status"] == "insufficient_data" and calls == []


def test_sufficient_data_does_not_train_by_default(tmp_path: Path) -> None:
    config = _config(
        tmp_path,
        min_records=10,
        min_fault_classes=2,
        min_records_per_fault=5,
        min_vehicles=10,
        min_mechanics=10,
        min_variants=2,
        min_test_records=2,
        max_fault_share=0.5,
    )
    records = [_record(f"c{i}", f"v{i}", f"m{i}", fault=i % 2) for i in range(10)]
    report = evaluate(split_records(records, config.split), config)
    assert report["status"] == "ready"
    assert report["training_performed"] is False
    assert report["baseline"]["test"]["top1_hit_rate"] == 1.0
    assert report["baseline"]["all"]["mechanic_rejection_rate"] == 1.0


def test_cli_writes_evaluation_report(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "get_settings", lambda: Settings(_env_file=None, environment="test"))
    dataset = tmp_path / "dataset.jsonl"
    dataset.write_text(_record("c", "v", "m").model_dump_json() + "\n", encoding="utf-8")
    report_path = tmp_path / "report.json"
    assert cli.main(["evaluate", "--dataset", str(dataset), "--report", str(report_path)]) == 0
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["status"] == "insufficient_data" and report["training_performed"] is False

    payload = _record("c", "v", "m").model_dump(mode="json")
    payload["variant"]["generation"] = "kisi@example.com"
    dirty = tmp_path / "dirty.jsonl"
    dirty.write_text(json.dumps(payload) + "\n", encoding="utf-8")
    with pytest.raises(PrivacyError):
        cli.run_evaluation(dirty, default_config())
