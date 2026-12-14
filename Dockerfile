# Render free web service. Listens on $PORT (Render sets it; local default is 10000).
# Build: docker build -t atrium-api .
FROM python:3.11-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd -m -u 1000 user

ENV HOME=/home/user \
    PATH=/usr/local/bin:/usr/bin:/bin \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    FASTEMBED_CACHE_PATH=/home/user/.cache/fastembed \
    OMP_NUM_THREADS=1 \
    ORT_NUM_THREADS=1

WORKDIR /home/user/app

COPY --chown=user:user backend/requirements.txt /home/user/app/requirements.txt
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r /home/user/app/requirements.txt \
    && mkdir -p /home/user/.cache/fastembed \
    && chown -R user:user /home/user

USER user

# Bake the ONNX weights into the image so a cold start does not download them.
RUN python -c "from fastembed import TextEmbedding; TextEmbedding(model_name='BAAI/bge-small-en-v1.5', cache_dir='/home/user/.cache/fastembed', threads=1)"

COPY --chown=user:user backend/app /home/user/app/app
COPY --chown=user:user backend/sample_docs /home/user/app/sample_docs

EXPOSE 10000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-10000} --workers 1 --limit-concurrency 4"]
