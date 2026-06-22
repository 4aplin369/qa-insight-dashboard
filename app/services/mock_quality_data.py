import json
from pathlib import Path

from app.models import QualityReport


DATA_FILE = Path(__file__).resolve().parents[2] / "data" / "mock_quality_report.json"


def get_quality_report() -> QualityReport:
    """Load demo QA metrics until the TestIT integration is connected."""
    with DATA_FILE.open(encoding="utf-8") as file:
        raw_report = json.load(file)

    return QualityReport.model_validate(raw_report)

