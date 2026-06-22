# QA Insight Dashboard

Backend for a QA dashboard with autotest metrics: total tests, passed/failed/skipped,
flaky tests, and stability trend.

For now the project uses mock data. Later the same service layer can be replaced with
a TestIT API client.

## Stack

- Python
- FastAPI
- Pydantic
- Pytest

## Project structure

```text
app/
  main.py                     # FastAPI routes
  models.py                   # API response models
  services/
    mock_quality_data.py      # temporary mock data source
data/
  mock_quality_report.json    # demo QA metrics
tests/
  test_api.py                 # API smoke tests
```

## Local run

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open the API docs:

```text
http://127.0.0.1:8000/docs
```

Useful endpoints:

- `GET /health`
- `GET /api/report`
- `GET /api/summary`
- `GET /api/trend`
- `GET /api/tests/failed`
- `GET /api/tests/flaky`

## Next step

Add a `TestITClient` service that fetches real launches and test results from TestIT,
then convert them into the same `QualityReport` model.
