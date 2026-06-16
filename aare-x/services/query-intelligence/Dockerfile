FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends gcc && rm -rf /var/lib/apt/lists/*
COPY services/query-intelligence/requirements.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
RUN python -m spacy download en_core_web_sm
COPY shared/ shared/
COPY services/query-intelligence/ .
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001"]
