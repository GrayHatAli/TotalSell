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

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN chmod +x /app/docker-entrypoint.sh

EXPOSE 8000

ENTRYPOINT ["/app/docker-entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]

