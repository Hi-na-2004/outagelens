FROM python:3.12-slim
WORKDIR /srv
ENV PYTHONUNBUFFERED=1 HF_HOME=/srv/.hf
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ENV MODEL_CACHE_DIR=/srv/.models
COPY app ./app
COPY scripts ./scripts
RUN python -m scripts.download_models
COPY . .
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
