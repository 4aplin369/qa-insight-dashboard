FROM python:3.12-slim

WORKDIR /app

# Зависимости отдельно — кешируется лучше
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Код приложения
COPY main.py config.py storage.py analysis.py testit.py index.html ./
COPY api ./api

# Папка под базу (тех-долг и заметки)
RUN mkdir -p data

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
