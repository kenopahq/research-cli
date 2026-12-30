FROM python:3.12-slim-bookworm AS build
WORKDIR /build
COPY pyproject.toml README.md ./
COPY src/research_cli/ src/research_cli/
RUN python -m pip install --disable-pip-version-check --no-cache-dir --no-compile --prefix=/install .

FROM python:3.12-slim-bookworm
ARG REVISION=unknown
LABEL org.opencontainers.image.revision=$REVISION
COPY --from=build /install/ /usr/local/
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/tmp RESEARCH_CLI_NO_ENV_FILE=1
USER 10001:10001
EXPOSE 8080
CMD ["python", "-m", "research_cli.hosted", "--bind", "0.0.0.0", "--port", "8080", "--config", "/run/secrets/research_callers"]
