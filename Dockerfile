# Hugging Face Docker Spaces build from the repository root.
# Local equivalent from the backend folder: docker build -t atrium-api backend
# https://huggingface.co/docs/hub/spaces-sdks-docker
FROM python:3.11-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd -m -u 1000 user

ENV HOME=/home/user \
    PATH=/home/user/.local/bin:/usr/local/bin:/usr/bin:/bin \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HF_HOME=/home/user/.cache/huggingface \
    SENTENCE_TRANSFORMERS_HOME=/home/user/.cache/sentence-transformers \
    HF_HUB_DISABLE_TELEMETRY=1 \
    TOKENIZERS_PARALLELISM=false

WORKDIR /home/user/app

COPY --chown=user:user backend/requirements.txt /home/user/app/requirements.txt
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r /home/user/app/requirements.txt \
    && mkdir -p /home/user/.cache/huggingface /home/user/.cache/sentence-transformers \
    && chown -R user:user /home/user

USER user

# Bake BGE into the image so a cold Space does not download weights on boot.
RUN python -c "from langchain_huggingface import HuggingFaceEmbeddings; HuggingFaceEmbeddings(model_name='BAAI/bge-small-en-v1.5', model_kwargs={'device': 'cpu'}, encode_kwargs={'normalize_embeddings': True})"

COPY --chown=user:user backend/app /home/user/app/app
COPY --chown=user:user backend/sample_docs /home/user/app/sample_docs

EXPOSE 7860
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860"]
