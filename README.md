# QA Insight Dashboard

Дашборд для мониторинга автотестов: результаты последних прогонов по джобам, флаки-тесты, тех-долг и заметки команды. Бэкенд — FastAPI в `app/`, данные о тестах тянутся из TestIT, тех-долг и заметки хранятся локально в SQLite. Фронтенд — статический `frontend/index.html`, отдаётся тем же сервером.

## Требования

- Python 3.11+
- Доступ к вашему инстансу TestIT (URL, токен, ID проекта)

## Установка

```bash
cd qa-insight-dashboard
python -m venv .venv
```

Активация окружения:

```bash
# Windows PowerShell
.\.venv\Scripts\Activate.ps1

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
# Порт дашборда: http://localhost:8000
APP_PORT=8000
TESTIT_BASE_URL=https://your-instance.testit.software
TESTIT_TOKEN=ваш-приватный-токен
TESTIT_PROJECT_ID=id-проекта-в-testit
TESTIT_PROJECT_UI_ID=короткий-числовой-id-проекта

# необязательно, значения по умолчанию:
TESTIT_TIMEOUT=90
TESTIT_VERIFY_SSL=True
RUNS_TAKE=200
FLAKY_WINDOW=5
CACHE_TTL=120
DB_PATH=data/qa.db
```

Токен создаётся в TestIT в настройках профиля (Personal API token). `TESTIT_PROJECT_ID` — внутренний ID для запросов API. `TESTIT_PROJECT_UI_ID` — короткий числовой ID из URL интерфейса; он используется при открытии прогона в браузере.

## Запуск

```bash
python -m app.main
```

Дашборд будет доступен на [http://localhost:8000](http://localhost:8000). При старте автоматически создаётся SQLite-база по пути из `DB_PATH` (по умолчанию `data/qa.db`).

## Проверка

```bash
curl http://localhost:8000/api/health
```

Ответ вида `{"status": "ok", "testit": true, ...}` означает, что связь с TestIT настроена верно.

## API

- `GET /api/health` — статус приложения и связь с TestIT
- `GET /api/jobs` и `GET /api/tests` — последние прогоны, сгруппированные по джобам (`/api/tests` — алиас)
- `GET /api/flaky` — только флаки-тесты
- `GET /api/broken` — джобы, которые падают во всём анализируемом окне
- `GET /api/runs/{run_id}/results` — тесты и результаты конкретного прогона
- `POST /api/refresh` — сбросить кеш и перечитать данные из TestIT
- `GET/POST /api/debt`, `PATCH/DELETE /api/debt/{id}` — тех-долг
- `GET/PUT /api/notes` — заметки команды

## Как формируется выборка

- Дашборд читает прогоны всего проекта по `TESTIT_PROJECT_ID`; тест-план не учитывается.
- В Jenkins загружаются 2000 последних прогонов проекта (`RUNS_TAKE=2000`), новые сначала.
- Прогоны группируются по имени джобы; текст в квадратных скобках в конце имени не влияет на группировку.
- Важно: на вкладке «Результаты» показываются только джобы, в имени которых есть `_224_201`. Например, имя только с `_201` будет скрыто.
- Flaky рассчитывается по пяти последним завершённым прогонам джобы. Если есть и зелёные, и красные, джоба попадает в «Флаки»; один fail из пяти даёт 20%.
- Карточка на вкладке «Флаки» раскрывает эти пять прогонов: версию системы из квадратных скобок в имени прогона, дату и число упавших тестов.
- Результаты внутри прогона загружаются постранично по 500, пока не будут получены все.
- Кнопка «Обновить» сбрасывает backend-кеш и повторно читает прогоны из TestIT.

## Запуск через Docker

```bash
cp .env.example .env   # заполнить своими значениями
docker compose up --build
```

При `APP_PORT=8000` дашборд будет на [http://localhost:8000](http://localhost:8000). Данные тех-долга и заметок сохраняются в `./data` на хосте и переживают пересборку контейнера.

## Деплой через Jenkins

В репозитории есть `Source code/Jenkinsfile`, который собирает Docker-образ (`docker build .`) и поднимает контейнер на порту 8000. В Pipeline из SCM укажите Script Path `Source code/Jenkinsfile`. Перед первым запуском нужно:

1. В закрытом GitLab открыть `app/deployment_config.py` и заменить четыре заглушки:

```python
TESTIT_BASE_URL = "PASTE_TESTIT_BASE_URL_HERE"
TESTIT_TOKEN = "PASTE_TESTIT_PRIVATE_TOKEN_HERE"
TESTIT_PROJECT_ID = "PASTE_TESTIT_PROJECT_ID_HERE"
TESTIT_PROJECT_UI_ID = "PASTE_TESTIT_PROJECT_UI_ID_HERE"
```

Вставьте справа реальные URL TestIT, PrivateToken, API-ID проекта и короткий числовой UI-ID проекта, сохранив кавычки. В публичный репозиторий настоящие значения не коммитить.

2. Убедиться, что на агенте установлен Docker и пользователь `jenkins` имеет к нему доступ (группа `docker`).
3. Проверить, что порт 8000 свободен на агенте (иначе поменять `HOST_PORT` в `Source code/Jenkinsfile`).

Jenkins Credentials и `.env` для этого сценария не нужны. При локальном запуске значения из `.env` по-прежнему имеют приоритет над `app/deployment_config.py`.

Данные тех-долга и заметок монтируются с хоста (`/var/lib/qa-dashboard/data`), чтобы переживать пересоздание контейнера.

## Публикация под префиксом Nginx

Фронтенд автоматически учитывает путь, по которому он открыт. Например, страница `https://bre-team.office.bercut.ru/qa-dashboard/` обращается к API по адресу `/qa-dashboard/api/...`, не занимая общий `/api` основного WebUI.

Пример конфигурации Nginx:

```nginx
location = /qa-dashboard {
    return 301 /qa-dashboard/;
}

location /qa-dashboard/ {
    proxy_pass http://10.163.225.176:8000/;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Forwarded-Prefix /qa-dashboard;
}
```

Слэш в конце `proxy_pass http://10.163.225.176:8000/;` обязателен: Nginx снимет префикс `/qa-dashboard/`, и FastAPI получит обычные пути `/api/...`. После изменения проверьте конфигурацию через `nginx -t` и перезагрузите Nginx.

## Структура проекта

```text
app/
├── main.py                  — FastAPI и API-эндпоинты
├── config.py                — настройки из переменных окружения и .env
├── deployment_config.py     — значения TestIT для Jenkins-деплоя
├── storage.py               — SQLite-хранилище
├── analysis.py              — анализ прогонов и флаки
└── integrations/
    └── testit.py            — клиент TestIT API
frontend/
└── index.html               — статический интерфейс
tests/
└── test_dashboard_logic.py — тесты логики flaky и пагинации
Source code/
└── Jenkinsfile              — CI/CD; Script Path не меняется
data/                           — локальная SQLite-база, не коммитится
Dockerfile                      — сборка контейнера
docker-compose.yml              — локальный Docker-запуск
requirements.txt                — Python-зависимости
.env.example                    — пример конфигурации
```
