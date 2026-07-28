"""
TestIT API client for the QA dashboard.

All TestIT-specific request/response shaping lives here so the rest of the
application can work with small dashboard-oriented dictionaries.
"""

from __future__ import annotations

import httpx

from app.config import settings


OUTCOME_MAP = {
    "Passed": "P",
    "Failed": "F",
    "Blocked": "F",
    "Skipped": "S",
    "InProgress": None,
}

STATUS_MAP = {
    "passed": "P",
    "succeeded": "P",
    "success": "P",
    "failed": "F",
    "blocked": "F",
    "error": "F",
    "inprogress": "I",
    "in_progress": "I",
    "running": "I",
    "pending": "I",
    "incomplete": "I",
    "skipped": "S",
    "skip": "S",
}


def _headers() -> dict:
    return {
        "Authorization": f"PrivateToken {settings.testit_token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }


def _client() -> httpx.Client:
    return httpx.Client(
        base_url=settings.testit_base_url.rstrip("/"),
        headers=_headers(),
        timeout=settings.testit_timeout,
        verify=settings.testit_verify_ssl,
    )


def search_autotests(project_id: str, take: int = 200) -> list[dict]:
    body = {
        "filter": {
            "projectIds": [project_id],
            "isDeleted": False,
        },
        "includes": {},
    }
    with _client() as c:
        r = c.post(
            "/api/v2/autoTests/search",
            params={"Take": take},
            json=body,
        )
        r.raise_for_status()
        return r.json()


def search_test_runs(project_id: str, take: int = 200) -> list[dict]:
    body = {
        "projectIds": [project_id],
        "isDeleted": False,
    }
    runs: list[dict] = []
    page_size = min(500, take)
    with _client() as c:
        while len(runs) < take:
            current_take = min(page_size, take - len(runs))
            r = c.post(
                "/api/v2/testRuns/search",
                params={
                    "Skip": len(runs),
                    "Take": current_take,
                    "OrderBy": "createdDate DESC",
                },
                json=body,
            )
            r.raise_for_status()
            page = r.json()
            runs.extend(page)
            if len(page) < current_take:
                break
    return runs


def search_run_results(run_id: str, page_size: int = 500) -> list[dict]:
    body = {
        "testRunIds": [run_id],
    }
    results: list[dict] = []
    with _client() as c:
        while True:
            r = c.post(
                "/api/v2/testResults/search",
                params={
                    "Skip": len(results),
                    "Take": page_size,
                    "OrderBy": "createdDate ASC",
                },
                json=body,
            )
            r.raise_for_status()
            page = r.json()
            results.extend(page)
            if len(page) < page_size:
                break
    return results


def get_test_history(autotest_id: str, take: int) -> list[dict]:
    with _client() as c:
        r = c.post(
            f"/api/v2/autoTests/{autotest_id}/testResults/search",
            params={"Take": take, "OrderBy": "createdDate DESC"},
            json={},
        )
        r.raise_for_status()
        return r.json()


def normalize_history(raw_results: list[dict]) -> list[str]:
    chrono = list(reversed(raw_results))
    out: list[str] = []
    for item in chrono:
        mapped = OUTCOME_MAP.get(item.get("outcome"))
        if mapped is not None:
            out.append(mapped)
    return out


def _compact_status(value) -> str:
    if value is None:
        return "S"
    if isinstance(value, dict):
        for key in ("type", "code", "name"):
            mapped = _compact_status(value.get(key))
            if mapped != "S":
                return mapped
        return "S"
    normalized = str(value).replace(" ", "").replace("-", "").lower()
    return STATUS_MAP.get(normalized, "S")


def run_status(run: dict) -> str:
    state = _compact_status(run.get("state") or run.get("stateName"))
    if state == "I":
        return "I"

    status = _compact_status(run.get("status"))
    if status == "I":
        return "I"

    stats = (run.get("statistics") or {}).get("statuses") or {}
    failed = (stats.get("failed") or 0) + (stats.get("blocked") or 0)
    passed = stats.get("passed") or 0
    in_progress = (stats.get("inProgress") or 0) + (stats.get("incomplete") or 0)

    # Фактическая статистика тестов надёжнее общего status прогона:
    # даже один failed/blocked делает завершённый прогон красным.
    if failed:
        return "F"
    if status == "F":
        return "F"
    if in_progress:
        return "I"
    if passed:
        return "P"
    if status == "P":
        return "P"
    return status


def result_outcome(result: dict) -> str:
    outcome = result.get("outcome")
    if outcome:
        return outcome
    compact = _compact_status(result.get("status"))
    return {
        "P": "Passed",
        "F": "Failed",
        "I": "InProgress",
        "S": "Skipped",
    }.get(compact, "Skipped")


def build_project_runs_url() -> str:
    """Страница прогонов проекта в UI TestIT (использует короткий UI ID)."""
    return f"{settings.testit_base_url.rstrip('/')}/projects/{settings.testit_project_ui_id}/test-runs"


def build_run_url(run_id: str | None) -> str | None:
    if not run_id:
        return None
    return f"{build_project_runs_url()}/{run_id}"


def check_connection() -> bool:
    try:
        search_test_runs(settings.testit_project_id, take=1)
        return True
    except Exception:
        return False
