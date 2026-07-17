# QA Dashboard

Дашборд для мониторинга автотестов: результаты последних прогонов по джобам, флаки-тесты, тех-долг и заметки команды. Бэкенд — FastAPI, данные о тестах тянутся из TestIT, тех-долг и заметки хранятся локально в SQLite. Фронтенд — статический `index.html`, отдаётся тем же сервером.

## Требования

- Python 3.11+ (в проекте используется venv на 3.14)
- Доступ к вашему инстансу TestIT (URL, токен, ID проекта)

## Установка

```bash
cd qa_dashboard_new
python -m venv .venv
```

Активация окружения:

```bash
# Windows
.venv\Scripts\activate

# Linux / macOS
source .venv/bin/activate
```

Установка зависимостей:

```bash
pip install -r requirements.txt
```

## Настройка

Скопируйте `.env.example` в `.env` и подставьте свои значения:

```bash
cp .env.example .env
```

```env
# http://localhost:APP_PORT
APP_PORT=8000
TESTIT_BASE_URL=https://your-instance.testit.software
TESTIT_TOKEN=ваш-приватный-токен
TESTIT_PROJECT_ID=id-проекта-в-testit

# необязательно, значения по умолчанию:
TESTIT_TIMEOUT=90
TESTIT_VERIFY_SSL=True
RUNS_TAKE=200
FLAKY_WINDOW=5
CACHE_TTL=120
DB_PATH=data/qa.db
```

Токен создаётся в TestIT в настройках профиля (Personal API token). `TESTIT_PROJECT_ID` берётся из URL проекта в TestIT.

## Запуск

```bash
python main.py
```

Дашборд будет доступен на [http://localhost:8000](http://localhost:8000). При старте автоматически создаётся SQLite-база по пути из `DB_PATH` (по умолчанию `data/qa.db`).

## Проверка

```bash
curl http://localhost:8000/api/health
```

Ответ вида `{"status": "ok", "testit": true, ...}` означает, что связь с TestIT настроена верно.

## API

- `GET /api/health` — статус приложения и связь с TestIT
- `GET /api/tests` — все тесты с историей и флагами флаки
- `GET /api/flaky` — только флаки-тесты
- `POST /api/refresh` — сбросить кеш и перечитать данные из TestIT
- `GET/POST /api/debt`, `PATCH/DELETE /api/debt/{id}` — тех-долг
- `GET/PUT /api/notes` — заметки команды

## Запуск через Docker

```bash
cp .env.example .env   # заполнить своими значениями
docker compose up --build
```

Дашборд будет на [http://localhost:8000](http://localhost:8000). Данные тех-долга и заметок сохраняются в `./data` на хосте и переживают пересборку контейнера.

## Деплой через Jenkins

В репозитории есть `Jenkinsfile`, который собирает Docker-образ (`docker build .`) и поднимает контейнер на порту 8000. Перед первым запуском нужно:

1. Добавить в Jenkins → Manage Credentials секреты `testit-token`, `testit-base-url`, `testit-project-id`.
2. Убедиться, что на агенте установлен Docker и пользователь `jenkins` имеет к нему доступ (группа `docker`).
3. Проверить, что порт 8000 свободен на агенте (иначе поменять `HOST_PORT` в `Jenkinsfile`).

Данные тех-долга и заметок монтируются с хоста (`/var/lib/qa-dashboard/data`), чтобы переживать пересоздание контейнера.

## Структура проекта

```
main.py, config.py, storage.py, analysis.py, testit.py  — бэкенд (FastAPI)
index.html                                               — фронтенд дашборда
api/api.json                                             — Swagger-спека TestIT (справочно)
data/                                                     — локальная SQLite-база (тех-долг, заметки), не коммитится
Dockerfile, docker-compose.yml, .env.example             — запуск в контейнере
Jenkinsfile                                              — CI/CD деплой
```

Локально в проекте также есть папки `design/` (черновик JSX-прототипа интерфейса) и `scripts/` (вспомогательные CLI-утилиты для ручных запросов к TestIT) — они не используются приложением и добавлены в `.gitignore`, поэтому в репозиторий на GitHub не попадают.
