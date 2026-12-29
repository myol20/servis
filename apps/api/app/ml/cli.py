"""Command line entry points for ML data preparation.

python -m app.ml.cli export --output ml-exports/run-1
python -m app.ml.cli evaluate --dataset ml-exports/run-1/dataset.jsonl --report report.json
"""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import build_engine
from app.ml.config import ReadinessConfig, resolve_config
from app.ml.evaluation import evaluate
from app.ml.export import DatasetExporter, dump, read_jsonl, write_jsonl
from app.ml.privacy import PrivacyError, ensure_clean
from app.ml.split import split_records


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def run_export(
    db: Session, settings: Settings, config: ReadinessConfig, output: Path
) -> dict[str, Any]:
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(f"{output} is not empty")
    exporter = DatasetExporter(db, settings, config)
    result = exporter.build()
    split = split_records(result.records, config.split)
    report = evaluate(split, config, export_summary=result.summary())
    output.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    try:
        for name, records in (
            ("dataset.jsonl", result.records),
            ("train.jsonl", split.train),
            ("test.jsonl", split.test),
        ):
            path = output / name
            write_jsonl(path, records)
            written.append(path)
        path = output / "report.json"
        _write_json(path, report)
        written.append(path)
        exporter.audit(
            result,
            train_records=len(split.train),
            test_records=len(split.test),
            readiness=report["status"],
        )
    except Exception:
        for path in written:
            path.unlink(missing_ok=True)
        raise
    return report


def run_evaluation(dataset: Path, config: ReadinessConfig) -> dict[str, Any]:
    records = read_jsonl(dataset)
    for record in records:
        ensure_clean(dump(record))
    return evaluate(split_records(records, config.split), config)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.ml.cli", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("export", help="Anonim veri setini dışa aktar")
    export.add_argument("--output", type=Path, required=True)
    export.add_argument("--config", type=Path)
    evaluation = commands.add_parser("evaluate", help="Veri hazırlık raporu üret")
    evaluation.add_argument("--dataset", type=Path, required=True)
    evaluation.add_argument("--report", type=Path, required=True)
    evaluation.add_argument("--config", type=Path)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    settings = get_settings()
    try:
        config = resolve_config(args.config or settings.ml_readiness_config_path)
        if args.command == "export":
            engine = build_engine(settings)
            try:
                with Session(engine, expire_on_commit=False) as db:
                    report = run_export(db, settings, config, args.output)
            finally:
                engine.dispose()
        else:
            report = run_evaluation(args.dataset, config)
            _write_json(args.report, report)
    except ValidationError as error:
        sys.stderr.write(f"Hata: geçersiz veri ({error.error_count()} alan)\n")
        return 1
    except (PrivacyError, FileExistsError, ValueError) as error:
        sys.stderr.write(f"Hata: {error}\n")
        return 1
    sys.stdout.write(f"{report['message']}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
