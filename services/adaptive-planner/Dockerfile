FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends gcc && rm -rf /var/lib/apt/lists/*
COPY services/adaptive-planner/requirements.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY shared/ shared/
COPY services/adaptive-planner/ .
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8002"]
