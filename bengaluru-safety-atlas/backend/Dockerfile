FROM python:3.12-slim
WORKDIR /srv
RUN pip install --no-cache-dir fastapi "uvicorn[standard]"
COPY app app
COPY pipeline pipeline
COPY scripts scripts
RUN python scripts/make_demo_data.py && python -m pipeline.run --areas data/raw/areas.geojson --incidents data/raw/incidents.csv --sources data/raw/sources.json --out data/processed/atlas.json
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
