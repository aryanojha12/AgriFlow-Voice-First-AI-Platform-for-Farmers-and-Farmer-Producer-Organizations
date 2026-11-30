# AgriFlow API (FastAPI). Used by docker-compose.yml locally and by render.yaml on Render.
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    TZ=Asia/Kolkata \
    DATABASE_URL=sqlite:////data/agriflow_demo.db

WORKDIR /srv
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app ./app
COPY docker_start.py .

# run without root; /data holds the demo database
RUN useradd --create-home --uid 10001 agriflow && mkdir /data && chown agriflow /data
USER agriflow

EXPOSE 8000
CMD ["python", "docker_start.py"]
