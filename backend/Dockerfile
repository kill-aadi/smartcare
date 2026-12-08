# Two images from one file:
#   dev  — Django dev server with live reload (docker compose bind-mounts the source over /app).
#   prod — gunicorn + whitenoise, no dev dependencies; what Azure Container Apps runs (v2).
FROM python:3.12-slim AS base

COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /uvx /bin/

# The virtualenv lives outside /app so the bind-mount of ./backend over /app doesn't hide it.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project --no-dev


FROM base AS dev

RUN uv sync --frozen --no-install-project

COPY . .

# On Linux, bind-mounted files keep the host owner, so the dev user must share your UID to write
# migrations and coverage files. Set APP_UID/APP_GID in .env (see .env.example); macOS doesn't need it.
ARG APP_UID=10001
ARG APP_GID=10001
RUN groupadd --gid "$APP_GID" app \
    && useradd --uid "$APP_UID" --gid "$APP_GID" --create-home app \
    && mkdir -p /app/media \
    && chown -R app /app
USER app

EXPOSE 8000
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]


FROM base AS prod

COPY . .

# Static files are collected at build time; the key is a throwaway used only for this command.
RUN DEBUG=false SECRET_KEY=collectstatic-only STATIC_STORAGE=manifest \
    python manage.py collectstatic --noinput

ARG APP_VERSION=dev
ENV APP_VERSION=$APP_VERSION

RUN useradd --uid 10001 --create-home app \
    && mkdir -p /app/media \
    && chown -R app /app/media
USER app

EXPOSE 8000
# Migrations are not run here: in Azure they run as a Container Apps job before each deploy.
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", \
     "--threads", "4", "--timeout", "60", "--access-logfile", "-"]
