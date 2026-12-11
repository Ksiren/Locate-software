FROM python:3.15.3-slim-trixie@sha256:3d798c82cc312c95993cb79b1b22b02c838fc5fa6f43beb5cffe75d067cadc4e

WORKDIR /app
COPY debian-packages.lock .
RUN --mount=type=tmpfs,target=/var/lib/apt/lists \
    xargs -a debian-packages.lock apt-get install \
        --snapshot=20261211T060000Z --update --no-install-recommends -y

COPY pyproject.toml requirements.lock README.md ./
COPY src/ src/
COPY migrations/ migrations/
RUN python -m pip install --no-cache-dir -c requirements.lock pip . \
    && python -m pip check

USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "locate.bootstrap:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
