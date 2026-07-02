"""
Слой работы с TestIT API.

Весь код, специфичный для TestIT, собран здесь. Если что-то в вашем
инстансе отличается (имена полей, фильтры), править нужно только этот файл.

Опирается на эндпоинты из вашего Swagger (api.json):
  - POST /api/v2/autoTests/search                      — список автотестов
  - POST /api/v2/autoTests/{id}/testResults/search     — история результатов теста
Авторизация: заголовок  Authorization: PrivateToken <ключ>
"""

import httpx
from config import settings

# Маппинг статусов TestIT -> наши три состояния для цепочки/флаки.
#   Passed            -> "P"  (зелёный)
#   Failed / Blocked  -> "F"  (красный)
#   Skipped           -> "S"  (серый)
#   InProgress        -> None (тест ещё бежит, пропускаем)
OUTCOME_MAP = {
    "Passed": "P",
    "Failed": "F",
    "Blocked": "F",
    "Skipped": "S",
    "InProgress": None,
}


def _headers() -> dict:
    return {
        "Authorization": f"PrivateToken {settings.testit_token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }


def _client() -> httpx.Client:
    # base_url берётся из настроек (ваш облачный домен TestIT)
    return httpx.Client(
        base_url=settings.testit_base_url.rstrip("/"),
        headers=_headers(),
        timeout=settings.testit_timeout,
        verify=settings.testit_verify_ssl,
    )


def search_autotests(project_id: str, take: int = 200) -> list[dict]:
    """
    Возвращает список автотестов проекта.
    Тело запроса — модель AutoTestSearchApiModel из Swagger.
    """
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


def get_test_history(autotest_id: str, take: int) -> list[dict]:
    """
    История результатов одного автотеста.
    Эндпоинт: POST /api/v2/autoTests/{id}/testResults/search
    Сортируем по дате создания по убыванию и берём последние `take`.
    """
    body: dict = {}  # без доп. фильтров — берём все исходы
    with _client() as c:
        r = c.post(
            f"/api/v2/autoTests/{autotest_id}/testResults/search",
            params={"Take": take, "OrderBy": "createdDate DESC"},
            json=body,
        )
        r.raise_for_status()
        return r.json()


def normalize_history(raw_results: list[dict]) -> list[str]:
    """
    Превращает сырой ответ TestIT в массив "P"/"F"/"S",
    отсортированный от старых к новым (как ждёт фронтенд).
    InProgress отбрасываем.
    """
    # ответ приходит DESC (новые первыми) — развернём в ASC
    chrono = list(reversed(raw_results))
    out: list[str] = []
    for item in chrono:
        mapped = OUTCOME_MAP.get(item.get("outcome"))
        if mapped is not None:
            out.append(mapped)
    return out


def check_connection() -> bool:
    """Лёгкая проверка, что токен и URL рабочие."""
    try:
        with _client() as c:
            r = c.get("/api/v2/customAttributes/searchGlobal", params={"Take": 1})
            return r.status_code in (200, 400)  # 400 = достучались, но запрос не тот
    except Exception:
        return False
