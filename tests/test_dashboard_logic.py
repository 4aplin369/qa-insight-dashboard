import sys
import types
import unittest
from types import SimpleNamespace
from unittest.mock import patch


# Тесты чистой логики не требуют сети и установки runtime-зависимостей.
httpx_stub = types.ModuleType("httpx")
httpx_stub.Client = object
sys.modules.setdefault("httpx", httpx_stub)

config_stub = types.ModuleType("app.config")
config_stub.settings = SimpleNamespace(
    flaky_window=5,
    testit_base_url="https://testit.example",
    testit_project_id="project-id",
    testit_project_ui_id="123456",
    testit_token="token",
    testit_timeout=10,
    testit_verify_ssl=True,
)
sys.modules["app.config"] = config_stub

from app import analysis
from app.integrations import testit


def make_run(index, *, status_type="Succeeded", passed=10, failed=0, blocked=0, state="Completed", version="build:1"):
    return {
        "id": f"run-{index}",
        "name": f"Example_224_201 [{version}]",
        "state": state,
        "status": {"type": status_type, "code": status_type, "name": status_type},
        "statistics": {
            "statuses": {
                "passed": passed,
                "failed": failed,
                "blocked": blocked,
                "skipped": 0,
                "inProgress": 0,
                "incomplete": 0,
            }
        },
        "createdDate": f"2026-07-{20 - index:02d}T10:00:00Z",
    }


class FlakyCalculationTests(unittest.TestCase):
    def test_project_runs_url_uses_numeric_ui_project_id(self):
        self.assertEqual(
            testit.build_project_runs_url(),
            "https://testit.example/projects/123456/test-runs",
        )

    def test_run_url_uses_numeric_ui_project_id(self):
        self.assertEqual(
            testit.build_run_url("run-id"),
            "https://testit.example/projects/123456/test-runs/run-id",
        )

    def test_failed_statistics_override_succeeded_run_status(self):
        run = make_run(1, status_type="Succeeded", passed=9, failed=1)
        self.assertEqual(testit.run_status(run), "F")

    def test_one_failure_in_five_completed_runs_is_twenty_percent_flaky(self):
        runs = [
            make_run(1),
            make_run(2),
            make_run(3, passed=9, failed=1),
            make_run(4),
            make_run(5),
        ]

        dashboard = analysis._build(runs)

        self.assertEqual(len(dashboard["flaky"]), 1)
        self.assertEqual(dashboard["flaky"][0]["fails"], 1)
        self.assertEqual(dashboard["flaky"][0]["passes"], 4)
        self.assertEqual(dashboard["flaky"][0]["flakeRate"], 20)

    def test_two_failures_and_two_passes_are_fifty_percent_flaky(self):
        runs = [
            make_run(1),
            make_run(2, passed=9, failed=1),
            make_run(3, passed=0, status_type="Pending"),
            make_run(4),
            make_run(5, passed=9, failed=1),
        ]

        dashboard = analysis._build(runs)

        self.assertEqual(len(dashboard["flaky"]), 1)
        self.assertEqual(dashboard["flaky"][0]["flakeRate"], 50)

    def test_in_progress_run_does_not_displace_older_completed_run(self):
        runs = [
            make_run(1),
            make_run(2, status_type="InProgress", passed=0, state="InProgress"),
            make_run(3),
            make_run(4),
            make_run(5),
            make_run(6, passed=9, failed=1),
        ]

        dashboard = analysis._build(runs)

        self.assertEqual(len(dashboard["flaky"]), 1)
        self.assertEqual(dashboard["flaky"][0]["windowSize"], 5)
        self.assertEqual(dashboard["flaky"][0]["flakeRate"], 20)

    def test_five_failures_are_broken_not_flaky(self):
        runs = [make_run(i, passed=9, failed=1) for i in range(1, 6)]

        dashboard = analysis._build(runs)

        self.assertEqual(dashboard["flaky"], [])
        self.assertEqual(len(dashboard["broken"]), 1)

    def test_flaky_runs_include_version_and_failed_test_count(self):
        runs = [
            make_run(1, version="NS:Notification System 2.29.1.41"),
            make_run(2, passed=7, failed=2, blocked=1, version="NS:Notification System 2.29.1.40"),
            make_run(3, version="NS:Notification System 2.29.1.39"),
            make_run(4, version="NS:Notification System 2.29.1.38"),
            make_run(5, version="NS:Notification System 2.29.1.37"),
        ]

        dashboard = analysis._build(runs)
        history = dashboard["flaky"][0]["runs"]

        self.assertEqual(len(history), 5)
        self.assertEqual(history[-1]["version"], "NS:Notification System 2.29.1.41")
        self.assertEqual(history[-2]["failed"], 2)
        self.assertEqual(history[-2]["blocked"], 1)
        self.assertEqual(history[-2]["failedTotal"], 3)


class _FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class _FakeClient:
    def __init__(self, items):
        self.items = items
        self.skips = []
        self.takes = []

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def post(self, _path, *, params, json):
        del json
        skip = params["Skip"]
        take = params["Take"]
        self.skips.append(skip)
        self.takes.append(take)
        return _FakeResponse(self.items[skip : skip + take])


class PaginationTests(unittest.TestCase):
    def test_all_run_results_are_loaded_in_pages(self):
        client = _FakeClient([{"id": i} for i in range(620)])

        with patch.object(testit, "_client", return_value=client):
            results = testit.search_run_results("run-id", page_size=500)

        self.assertEqual(len(results), 620)
        self.assertEqual(client.skips, [0, 500])

    def test_configured_number_of_runs_is_loaded_in_pages(self):
        client = _FakeClient([{"id": i} for i in range(1300)])

        with patch.object(testit, "_client", return_value=client):
            runs = testit.search_test_runs("project-id", take=1200)

        self.assertEqual(len(runs), 1200)
        self.assertEqual(client.skips, [0, 500, 1000])
        self.assertEqual(client.takes, [500, 500, 200])


if __name__ == "__main__":
    unittest.main()
