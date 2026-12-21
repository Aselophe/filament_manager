FROM python:3.12-slim-bookworm

# tzdata : Home Assistant transmet TZ, les horodatages utilisent l'heure locale du conteneur
RUN apt-get update \
    && apt-get install -y --no-install-recommends tzdata \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY config.yaml .
COPY app/ app/
COPY run.sh /run.sh
RUN chmod +x /run.sh

CMD ["/run.sh"]
