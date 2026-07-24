"""
Группировка прогонов по джобам и расчёт флаки-джоб.

Модель:
  - "прогон" (test run) = один запуск джобы Jenkins, у него есть статистика тестов.
  - "джоба" = группа прогонов с одинаковым именем.
  - "Результаты" — по одной строке на джобу, показываем её самый свежий прогон.
  - "Флаки" — джоба, у которой среди последних N (=settings.flaky_window) прогонов
    есть и P (успешный), и F (упал).
"""

import re
import time
from collections import defaultdict
from app.config import settings
from app.integrations import testit


# Имя прогона в TestIT иногда содержит «довески» в квадратных скобках:
# напр. "NSAuditExtTests_224_201 [LWSA:...][NS:Notification System 2.29.1.39]".
# Для группировки нас интересует только базовое имя джобы — отрезаем всё,
# что в скобках и после них.
_BRACKETS_RE = re.compile(r"\s*\[.*$")


def _job_key(run_name: str) -> str:
    """Базовое имя джобы — без [версий] и [агентов] в квадратных скобках."""
    name = (run_name or "").strip()
    return _BRACKETS_RE.sub("", name).strip() or "(без имени)"


def _extract_tags(run_name: str) -> str:
    """Содержимое скобок одной строкой — для подсветки версии последнего прогона."""
    if not run_name:
        return ""
    parts = re.findall(r"\[([^\]]+)\]", run_name)
    return " · ".join(parts)


def _trend(job_runs: list[dict], limit: int = 10) -> list[bool]:
    statuses = []
    for run in job_runs:
        status = testit.run_status(run)
        if status == "I":
            continue
        statuses.append(status == "P")
        if len(statuses) == limit:
            break
    return list(reversed(statuses))


def _build(runs: list[dict]) -> dict:
    """
    На вход — список прогонов проекта (новые первыми, как отдал TestIT).
    На выход:
      latest: список джоб с её последним прогоном  (для вкладки Результаты)
      flaky:  список нестабильных джоб с цепочкой   (для вкладки Флаки)
    """
    # Группируем по «чистому» имени джобы (без [версий] в скобках).
    # Внутри каждой группы — список прогонов от новых к старым.
    by_job: dict[str, list[dict]] = defaultdict(list)
    for run in runs:
        key = _job_key(run.get("name"))
        by_job[key].append(run)

    latest_jobs = []
    flaky_jobs = []
    broken_jobs = []

    for job_name, job_runs in by_job.items():
        # Самый свежий прогон джобы (он первый, потому что DESC)
        latest = job_runs[0]
        stats = (latest.get("statistics") or {}).get("statuses") or {}
        passed = stats.get("passed") or 0
        failed = stats.get("failed") or 0
        blocked = stats.get("blocked") or 0
        skipped = stats.get("skipped") or 0
        in_progress = stats.get("inProgress") or 0
        total = passed + failed + blocked + skipped + in_progress

        latest_jobs.append({
            "job": job_name,
            "tags": _extract_tags(latest.get("name")),
            "runId": latest.get("id"),
            "runUrl": testit.build_run_url(latest.get("id")) if latest.get("id") else None,
            "runName": latest.get("name"),
            "state": latest.get("state"),
            "status": testit.run_status(latest),  # P/F/S/I
            "passed": passed,
            "failed": failed,
            "blocked": blocked,
            "skipped": skipped,
            "total": total,
            "trend": _trend(job_runs),
            "startedDate": latest.get("startedDate") or latest.get("createdDate"),
            "completedDate": latest.get("completedDate"),
        })

        # Берём последние N завершённых прогонов. InProgress не должен
        # вытеснять из окна более старый завершённый прогон.
        completed_window = []
        for run in job_runs:
            status = testit.run_status(run)
            if status == "I":
                continue
            completed_window.append((run, status))
            if len(completed_window) == settings.flaky_window:
                break

        # В UI цепочка идёт от старого прогона к новому.
        window_meta = []
        for r, st in reversed(completed_window):
            rid = r.get("id")
            run_stats = (r.get("statistics") or {}).get("statuses") or {}
            run_passed = run_stats.get("passed") or 0
            run_failed = run_stats.get("failed") or 0
            run_blocked = run_stats.get("blocked") or 0
            run_skipped = run_stats.get("skipped") or 0
            window_meta.append({
                "status": st,
                "runId": rid,
                "runUrl": testit.build_run_url(rid) if rid else None,
                "runName": r.get("name"),
                "version": _extract_tags(r.get("name")),
                "date": r.get("startedDate") or r.get("createdDate"),
                "passed": run_passed,
                "failed": run_failed,
                "blocked": run_blocked,
                "failedTotal": run_failed + run_blocked,
                "skipped": run_skipped,
                "total": run_passed + run_failed + run_blocked + run_skipped,
            })
        chain_clean = [w["status"] for w in window_meta]

        has_p = "P" in chain_clean
        has_f = "F" in chain_clean
        is_broken = len(chain_clean) >= settings.flaky_window and all(st == "F" for st in chain_clean)
        if has_p and has_f:
            passes = chain_clean.count("P")
            fails = chain_clean.count("F")
            total_pf = passes + fails
            flake_rate = round(fails / total_pf * 100) if total_pf else 0
            last_flip = None
            for i in range(len(chain_clean) - 1, 0, -1):
                if {chain_clean[i], chain_clean[i - 1]} == {"P", "F"}:
                    last_flip = len(chain_clean) - 1 - i
                    break
            flaky_jobs.append({
                "job": job_name,
                "chain": chain_clean,           # ['P','F','P','P','F'] — для подсчётов
                "runs": window_meta,            # с id/url каждого прогона (включая I)
                "windowSize": len(chain_clean),
                "passes": passes,
                "fails": fails,
                "flakeRate": flake_rate,
                "runsAgo": last_flip,
                "lastRunId": latest.get("id"),
                "lastRunUrl": testit.build_run_url(latest.get("id")) if latest.get("id") else None,
            })
        elif is_broken:
            broken_jobs.append({
                "job": job_name,
                "chain": chain_clean,
                "runs": window_meta,
                "windowSize": len(chain_clean),
                "fails": chain_clean.count("F"),
                "lastRunId": latest.get("id"),
                "lastRunUrl": testit.build_run_url(latest.get("id")) if latest.get("id") else None,
                "lastFailedDate": latest.get("startedDate") or latest.get("createdDate"),
            })

    # Сортировки: последние прогоны — по дате (новые сверху), флаки — по нестабильности
    latest_jobs.sort(key=lambda j: (j["startedDate"] or ""), reverse=True)
    flaky_jobs.sort(key=lambda j: j["flakeRate"], reverse=True)
    broken_jobs.sort(key=lambda j: (j["fails"], j["lastFailedDate"] or ""), reverse=True)
    return {"latest": latest_jobs, "flaky": flaky_jobs, "broken": broken_jobs}


# --- кеш ---
_cache: dict = {"ts": 0, "data": None}


def get_dashboard(force: bool = False) -> dict:
    now = time.time()
    if not force and _cache["data"] is not None and now - _cache["ts"] < settings.cache_ttl:
        return _cache["data"]

    runs = testit.search_test_runs(settings.testit_project_id, take=settings.runs_take)
    data = _build(runs)
    _cache["data"] = data
    _cache["ts"] = now
    return data


async def get_all_tests(force: bool = False) -> list[dict]:
    return get_dashboard(force=force)["latest"]


async def get_flaky_tests(force: bool = False) -> list[dict]:
    return get_dashboard(force=force)["flaky"]


async def get_broken_tests(force: bool = False) -> list[dict]:
    return get_dashboard(force=force)["broken"]


async def get_run_results(run_id: str) -> list[dict]:
    results = testit.search_run_results(run_id)
    return [
        {
            "id": r.get("id"),
            "name": r.get("name") or r.get("autotestGlobalId") or "(без имени)",
            "outcome": testit.result_outcome(r),
            "configuration": r.get("configurationName") or r.get("configurationId"),
            "duration": r.get("duration") or r.get("durationInMs"),
            "startedOn": r.get("startedOn") or r.get("date") or r.get("createdDate"),
            "completedOn": r.get("completedOn"),
        }
        for r in results
    ]
