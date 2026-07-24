"""
Настройки QA Dashboard.

Переменные окружения и .env имеют приоритет. Если их нет (например, при
запуске из Jenkins), используются значения из app/deployment_config.py.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict

from app import deployment_config


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- App ---
    app_host: str = "0.0.0.0"
    app_port: int = 8000

    # --- TestIT ---
    testit_base_url: str = deployment_config.TESTIT_BASE_URL
    testit_token: str = deployment_config.TESTIT_TOKEN
    testit_project_id: str = deployment_config.TESTIT_PROJECT_ID
    testit_project_ui_id: str = deployment_config.TESTIT_PROJECT_UI_ID
    testit_timeout: float = 90.0
    testit_verify_ssl: bool = True

    # Сколько последних прогонов проекта тянуть из TestIT за один запрос.
    # При ~10 джобах × 5 окно достаточно ~50, но возьмём с запасом, чтобы
    # охватить редкие джобы. Можно увеличить, если джоб больше.
    runs_take: int = 200

    # --- Логика флаки ---
    # Окно: сколько последних прогонов джобы смотрим
    flaky_window: int = 5

    # --- Хранилище тех-долга и заметок ---
    db_path: str = "data/qa.db"

    # --- Кеш данных в секундах ---
    cache_ttl: int = 120


settings = Settings()
