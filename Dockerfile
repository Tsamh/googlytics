FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY config ./config
COPY dbt ./dbt
COPY googlytics ./googlytics

RUN useradd --create-home --uid 1000 etl && mkdir -p /app/data && chown -R etl:etl /app
USER etl

# Une exécution immédiate ; le service "planificateur" du compose sert le déploiement quotidien.
CMD ["python", "-m", "googlytics.flows"]
