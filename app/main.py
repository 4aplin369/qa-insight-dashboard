"""
FastAPI-приложение QA Dashboard.

Эндпоинты:
  GET    /api/health           — статус и проверка связи с TestIT
  GET    /api/tests            — все тесты с историей и флаги флаки
  GET    /api/flaky            — только флаки-тесты
  POST   /api/refresh          — сбросить кеш и перечитать из TestIT
  GET    /api/debt             — список тех-долга
  POST   /api/debt             — добавить задачу
  PATCH  /api/debt/{id}        — изменить (текст/приоритет/готово)
  DELETE /api/debt/{id}        — удалить
  GET    /api/notes            — получить заметки
  PUT    /api/notes            — сохранить заметки

Фронтенд (статика) отдаётся с корня /.
"""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app import analysis, storage
from app.config import settings
from app.integrations import testit

app = FastAPI(title="QA Dashboard", version="1.0")


@app.on_event("startup")
def _startup():
    storage.init_db()


# ---------- модели тела запроса ----------
class DebtIn(BaseModel):
    title: str
    prio: str = "med"
    effort: str = "M"


class DebtPatch(BaseModel):
    title: str | None = None
    prio: str | None = None
    effort: str | None = None
    done: bool | None = None


class NotesIn(BaseModel):
    text: str


# ---------- тесты ----------
@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "testit": testit.check_connection(),
        "window": settings.flaky_window,
        "testit_url": settings.testit_base_url,
        "testit_runs_url": testit.build_project_runs_url(),
    }


@app.get("/api/tests")
async def tests():
    return await analysis.get_all_tests()


@app.get("/api/jobs")
async def jobs():
    return await analysis.get_all_tests()


@app.get("/api/flaky")
async def flaky():
    return await analysis.get_flaky_tests()


@app.get("/api/broken")
async def broken():
    return await analysis.get_broken_tests()


@app.get("/api/runs/{run_id}/results")
async def run_results(run_id: str):
    return await analysis.get_run_results(run_id)


@app.post("/api/refresh")
def refresh():
    # Синхронные HTTP-запросы к TestIT FastAPI выполнит в thread pool,
    # поэтому длительное обновление не блокирует event loop приложения.
    data = analysis.get_dashboard(force=True)["latest"]
    return {"refreshed": len(data)}


# ---------- тех-долг ----------
@app.get("/api/debt")
def debt_list():
    return storage.list_debt()


@app.post("/api/debt")
def debt_add(body: DebtIn):
    if not body.title.strip():
        raise HTTPException(400, "title is empty")
    return storage.add_debt(body.title.strip(), body.prio, body.effort)


@app.patch("/api/debt/{item_id}")
def debt_update(item_id: int, body: DebtPatch):
    updated = storage.update_debt(item_id, body.title, body.prio, body.effort, body.done)
    if updated is None:
        raise HTTPException(404, "not found")
    return updated


@app.delete("/api/debt/{item_id}")
def debt_delete(item_id: int):
    if not storage.delete_debt(item_id):
        raise HTTPException(404, "not found")
    return {"deleted": item_id}


# ---------- заметки ----------
@app.get("/api/notes")
def notes_get():
    return {"text": storage.get_notes()}


@app.put("/api/notes")
def notes_set(body: NotesIn):
    return {"text": storage.set_notes(body.text)}


# ---------- статика фронтенда (отдаём в самом конце, чтобы не перебить /api) ----------
_frontend_dir = Path(__file__).resolve().parents[1] / "frontend"
app.mount("/", StaticFiles(directory=_frontend_dir, html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host=settings.app_host, port=settings.app_port)
