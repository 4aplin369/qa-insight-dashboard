"""
TestIT API client for the QA dashboard.

All TestIT-specific request/response shaping lives here so the rest of the
application can work with small dashboard-oriented dictionaries.
"""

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
    with _client() as c:
        r = c.post(
            "/api/v2/testRuns/search",
            params={"Take": take, "OrderBy": "createdDate DESC"},
            json=body,
        )
        r.raise_for_status()
        return r.json()


def search_run_results(run_id: str, take: int = 500) -> list[dict]:
    body = {
        "testRunIds": [run_id],
    }
    with _client() as c:
        r = c.post(
            "/api/v2/testResults/search",
            params={"Take": take, "OrderBy": "createdDate ASC"},
            json=body,
        )
        r.raise_for_status()
        return r.json()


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
    status = _compact_status(run.get("status"))
    if status != "S":
        return status

    state = _compact_status(run.get("state") or run.get("stateName"))
    if state == "I":
        return "I"

    stats = (run.get("statistics") or {}).get("statuses") or {}
    failed = (stats.get("failed") or 0) + (stats.get("blocked") or 0)
    passed = stats.get("passed") or 0
    in_progress = stats.get("inProgress") or 0
    if failed:
        return "F"
    if in_progress:
        return "I"
    if passed:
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


def build_run_url(run_id: str | None) -> str | None:
    if not run_id:
        return None
    return f"{settings.testit_base_url.rstrip('/')}/projects/{settings.testit_project_id}/test-runs/{run_id}"


def check_connection() -> bool:
    try:
        search_test_runs(settings.testit_project_id, take=1)
        return True
    except Exception:
        return False
