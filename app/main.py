from fastapi import FastAPI

from app.models import FailedTest, FlakyTest, QualityReport, QualitySummary, TrendPoint
from app.services.mock_quality_data import get_quality_report


app = FastAPI(
    title="QA Insight Dashboard API",
    description="Backend for QA metrics, stability trends, failed tests, and flaky tests.",
    version="0.1.0",
)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/report", response_model=QualityReport)
def read_report() -> QualityReport:
    return get_quality_report()


@app.get("/api/summary", response_model=QualitySummary)
def read_summary() -> QualitySummary:
    return get_quality_report().summary


@app.get("/api/trend", response_model=list[TrendPoint])
def read_trend() -> list[TrendPoint]:
    return get_quality_report().trend


@app.get("/api/tests/failed", response_model=list[FailedTest])
def read_failed_tests() -> list[FailedTest]:
    return get_quality_report().failed_tests


@app.get("/api/tests/flaky", response_model=list[FlakyTest])
def read_flaky_tests() -> list[FlakyTest]:
    return get_quality_report().flaky_tests

