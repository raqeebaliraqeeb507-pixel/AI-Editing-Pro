FROM python:3.12-slim

# ffmpeg (with libass for subtitles) + Noto fonts so Urdu/Arabic-script captions render correctly
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg fontconfig fonts-noto-core fonts-noto-ui-core \
    && rm -rf /var/lib/apt/lists/* && fc-cache -f

WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
ENV STORAGE_DIR=/data DB_PATH=/data/app.db
VOLUME /data
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
