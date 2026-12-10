FROM python:3.14.6-slim-bookworm@sha256:4c92ffcde4dd6f1ff72a24518f49fd4990b27134987dfa31a733badde66df9f8

WORKDIR /app
COPY pyproject.toml requirements.lock README.md ./
COPY src/ src/
COPY migrations/ migrations/
RUN python -m pip install --no-cache-dir -c requirements.lock . \
    && python -m pip check

USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "locate.bootstrap:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
