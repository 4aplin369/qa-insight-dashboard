"""
Настройки QA Dashboard. Читаются из переменных окружения / файла .env.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- App ---
    app_host: str = "0.0.0.0"
    app_port: int = 8000

    # --- TestIT ---
    testit_base_url: str = "https://CHANGE-ME.testit.software"
    testit_token: str = "CHANGE-ME"
    testit_project_id: str = "CHANGE-ME"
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
