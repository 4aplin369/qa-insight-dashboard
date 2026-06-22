from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


TestStatus = Literal["passed", "failed", "skipped"]


class QualitySummary(BaseModel):
    total: int = Field(ge=0)
    passed: int = Field(ge=0)
    failed: int = Field(ge=0)
    skipped: int = Field(ge=0)
    flaky: int = Field(ge=0)
    stability: float = Field(ge=0, le=100)


class TrendPoint(BaseModel):
    date: str
    stability: float = Field(ge=0, le=100)
    failed: int = Field(ge=0)
    flaky: int = Field(ge=0)


class FailedTest(BaseModel):
    name: str
    suite: str
    status: TestStatus
    error: str
    last_failed_at: datetime
    owner: str


class FlakyTest(BaseModel):
    name: str
    suite: str
    fail_rate: float = Field(ge=0, le=100)
    last_failed_at: datetime
    owner: str


class QualityReport(BaseModel):
    run_id: str
    project: str
    branch: str
    environment: str
    started_at: datetime
    finished_at: datetime
    summary: QualitySummary
    trend: list[TrendPoint]
    failed_tests: list[FailedTest]
    flaky_tests: list[FlakyTest]

