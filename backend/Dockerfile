FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# WeasyPrint (invoice PDFs) needs pango/harfbuzz at runtime, and the template's
# Persian labels and names need a font with Arabic coverage in the image.
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential curl \
       libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz0b libffi8 fonts-noto-core \
    && rm -rf /var/lib/apt/lists/*

# pg_dump/pg_restore for `python -m app.backup`. It must not be newer than the
# server: Debian trixie ships client 17, whose dumps a postgres:16 server rejects
# (`SET transaction_timeout`). PG_MAJOR must match the postgres image in
# docker-compose.yml; install the versioned client only.
ARG PG_MAJOR=16
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl gnupg \
    && install -d /usr/share/postgresql-common/pgdg \
    && curl -fsS https://www.postgresql.org/media/keys/ACCC4CF8.asc \
       -o /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc \
    && echo "deb [signed-by=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc] https://apt.postgresql.org/pub/repos/apt $(. /etc/os-release && echo "$VERSION_CODENAME")-pgdg main" \
       > /etc/apt/sources.list.d/pgdg.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends postgresql-client-${PG_MAJOR} \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN chmod +x /app/docker-entrypoint.sh

EXPOSE 8000

ENTRYPOINT ["/app/docker-entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]

