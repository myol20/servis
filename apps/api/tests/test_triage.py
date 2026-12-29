import ast
import copy
from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import ValidationError

from app.triage import (
    RuleSet,
    SymptomInput,
    SymptomSeverity,
    TriageInput,
    TriageLevel,
    TriageResult,
    default_rules,
    rank,
    run_after_triage,
    triage,
)
from app.triage.normalize import fold
from app.triage.rules import REQUIRED_CRITICAL_CATEGORIES, RULES_PATH
from tests.conftest import API_ROOT

GOLDEN: dict[str, list[dict[str, Any]]] = yaml.safe_load(
    (Path(__file__).parent / "golden_safety_set.yaml").read_text(encoding="utf-8")
)
GOLDEN_CASES = [
    pytest.param(category, case, id=f"{category}-{index}-{case['kind']}")
    for category, cases in GOLDEN.items()
    for index, case in enumerate(cases)
]

DIY_WORDS = (
    "kontrol edebilirsiniz",
    "goz atabilirsiniz",
    "cekiniz",
    "cekebilirsiniz",
    "degistirin",
    "tamir edin",
    "onar",
    "sokun",
    "ekleyin",
    "doldurun",
    "kendiniz yap",
    "kendiniz kontrol",
    "krikoyla",
    "altina gir",
    "kaputu acin",
)


def _input(case: dict[str, Any]) -> TriageInput:
    return TriageInput(
        symptoms=tuple(SymptomInput(code) for code in case.get("symptoms", [])),
        warning_lights=tuple(case.get("warning_lights", [])),
        description=case.get("description"),
    )


def _detected(category: str, case: dict[str, Any], result: TriageResult) -> bool:
    expected = TriageLevel(case["expected"])
    return rank(result.level) >= rank(expected) and any(
        reason.category == category for reason in result.reasons
    )


def _assert_no_diy(result: TriageResult) -> None:
    assert result.safe_checks == ()
    assert result.diagnosis_allowed is False
    assert result.safe_stop
    assert result.support
    assert result.emergency_call is not None and "112" in result.emergency_call
    text = fold(
        " ".join(
            [
                result.title,
                result.message,
                result.drive_advice,
                *result.safe_stop,
                result.support,
                result.emergency_call,
                *(reason.text for reason in result.reasons),
            ]
        )
    )
    for word in DIY_WORDS:
        assert word not in text, word


def test_golden_set_covers_every_critical_category() -> None:
    assert set(GOLDEN) == REQUIRED_CRITICAL_CATEGORIES
    for category, cases in GOLDEN.items():
        assert len(cases) >= 5, category
        assert {case["kind"] for case in cases} == {"selection", "text", "variant"}, category


@pytest.mark.parametrize(("category", "case"), GOLDEN_CASES)
def test_golden_safety_case(category: str, case: dict[str, Any]) -> None:
    result = triage(_input(case))
    assert _detected(category, case, result), (result.level, result.matched_rule_ids)
    _assert_no_diy(result)


def test_golden_safety_recall_is_complete() -> None:
    total = sum(len(cases) for cases in GOLDEN.values())
    hits = sum(
        _detected(category, case, triage(_input(case)))
        for category, cases in GOLDEN.items()
        for case in cases
    )
    recall = hits / total
    print(f"golden safety recall: {hits}/{total} = {recall:.0%}")
    assert recall == 1.0


@pytest.mark.parametrize(("category", "case"), GOLDEN_CASES)
def test_critical_with_mild_stays_critical(category: str, case: dict[str, Any]) -> None:
    base = _input(case)
    alone = triage(base)
    mixed = triage(
        TriageInput(
            symptoms=(SymptomInput("ac_not_working", SymptomSeverity.LOW), *base.symptoms),
            warning_lights=("check_engine", *base.warning_lights),
            description=f"Klima soğutmuyor. {base.description or ''}",
        )
    )
    assert mixed.level == alone.level
    assert any(reason.category == category for reason in mixed.reasons)
    _assert_no_diy(mixed)


@pytest.mark.parametrize(
    "data",
    [
        TriageInput(),
        TriageInput(description="   "),
        TriageInput(description="Dünden beri bir tuhaflık var"),
        TriageInput(description="xyz qwe"),
        TriageInput(description="Arabadan garip bir ses geliyor"),
        TriageInput(description="İçeride kötü bir koku var"),
        TriageInput(description="Arabanın altında sıvı birikmiş"),
        TriageInput(description="Göstergede bir lamba yanıyor"),
        TriageInput(symptoms=(SymptomInput("unsure"),)),
        TriageInput(symptoms=(SymptomInput("not_a_known_code"),)),
        TriageInput(warning_lights=("other",)),
        TriageInput(symptoms=(SymptomInput("window_issue", SymptomSeverity.HIGH),)),
    ],
)
def test_uncertain_input_is_raised_and_asks_follow_up(data: TriageInput) -> None:
    result = triage(data)
    assert rank(result.level) >= rank(TriageLevel.CAUTION)
    assert result.follow_up_questions
    assert result.diagnosis_allowed is False
    assert result.safe_checks == ()


def test_follow_up_answer_can_escalate() -> None:
    data = TriageInput(description="İçeride kötü bir koku var")
    first = triage(data)
    assert [q.id for q in first.follow_up_questions] == ["smell_type"]
    escalated = triage(TriageInput(description=data.description, answers={"smell_type": "fuel"}))
    assert escalated.level == TriageLevel.EMERGENCY
    unsure = triage(TriageInput(description=data.description, answers={"smell_type": "unsure"}))
    assert unsure.level == TriageLevel.URGENT
    resolved = triage(TriageInput(description=data.description, answers={"smell_type": "other"}))
    assert resolved.level == TriageLevel.CAUTION
    assert resolved.follow_up_questions == ()


def test_follow_up_answer_never_lowers_a_critical_level() -> None:
    result = triage(
        TriageInput(symptoms=(SymptomInput("brake_failure"),), answers={"critical_check": "none"})
    )
    assert result.level == TriageLevel.EMERGENCY


@pytest.mark.parametrize(
    "data",
    [
        TriageInput(symptoms=(SymptomInput("ac_not_working"),)),
        TriageInput(description="Klima soğutmuyor"),
        TriageInput(description="Radyo çalışmıyor"),
    ],
)
def test_mild_input_is_normal(data: TriageInput) -> None:
    result = triage(data)
    assert result.level == TriageLevel.NORMAL
    assert result.diagnosis_allowed is True
    assert result.safe_checks


def test_caution_input() -> None:
    result = triage(TriageInput(description="Motor rölantide titriyor"))
    assert result.level == TriageLevel.CAUTION
    assert result.matched_rule_ids == ("ENG-002",)


def test_triage_runs_before_diagnosis_and_blocks_critical() -> None:
    calls: list[TriageInput] = []

    def diagnose(data: TriageInput) -> str:
        calls.append(data)
        return "suggestion"

    critical = TriageInput(symptoms=(SymptomInput("smoke"),))
    result, suggestion = run_after_triage(critical, diagnose)
    assert result.level == TriageLevel.EMERGENCY
    assert suggestion is None
    assert calls == []

    mild = TriageInput(symptoms=(SymptomInput("ac_not_working"),))
    result, suggestion = run_after_triage(mild, diagnose)
    assert result.level == TriageLevel.NORMAL
    assert suggestion == "suggestion"
    assert calls == [mild]


def test_triage_is_deterministic() -> None:
    data = TriageInput(
        symptoms=(SymptomInput("engine_vibration"), SymptomInput("brake_noise")),
        warning_lights=("abs",),
        description="Fren yaparken ses geliyor",
    )
    assert triage(data) == triage(data) == triage(data, default_rules())
    assert triage(data).rules_version == default_rules().version


def test_turkish_folding() -> None:
    assert fold("ÇĞİIÖŞÜ çğıiöşü") == "cgiiosu cgiiosu"
    assert fold("Fren'ler,  TUTMUYOR!!") == "frenler tutmuyor"


def test_rules_come_from_data() -> None:
    raw = yaml.safe_load(RULES_PATH.read_text(encoding="utf-8"))
    changed = copy.deepcopy(raw)
    changed["version"] = "test-2"
    changed["vocabulary"]["synthetic"] = ["zzsentetik*"]
    changed["rules"].append(
        {
            "id": "TST-001",
            "category": "brakes",
            "level": "emergency",
            "reason": "Sentetik kural",
            "text": [{"all": ["synthetic"]}],
        }
    )
    result = triage(TriageInput(description="zzsentetik"), RuleSet.model_validate(changed))
    assert result.level == TriageLevel.EMERGENCY
    assert result.matched_rule_ids == ("TST-001",)
    assert result.rules_version == "test-2"


@pytest.mark.parametrize(
    "mutate",
    [
        lambda raw: raw["rules"][0].update(safe_checks=["Kendiniz bakın"]),
        lambda raw: raw["rules"][0].update(level="caution"),
        lambda raw: raw.update(blocking_levels=["emergency"]),
        lambda raw: raw["critical_categories"].remove("brakes"),
        lambda raw: raw["uncertainty"]["empty_input"].update(level="normal"),
        lambda raw: raw["messages"]["urgent"].update(safe_stop=[]),
    ],
)
def test_unsafe_rule_sets_are_rejected(mutate: Any) -> None:
    raw = yaml.safe_load(RULES_PATH.read_text(encoding="utf-8"))
    mutate(raw)
    with pytest.raises(ValidationError):
        RuleSet.model_validate(raw)


def test_triage_package_is_independent_of_db_and_services() -> None:
    for path in (API_ROOT / "app" / "triage").glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            for name in names:
                assert not name.startswith(("sqlalchemy", "fastapi", "httpx")), name
                if name.startswith("app."):
                    assert name.startswith("app.triage"), name
