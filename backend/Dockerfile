FROM python:3.13-slim

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Bake the default ONNX embedding model into the image (embeddings run client-side).
# Fetch with curl --retry: chromadb's built-in downloader times out on slow links.
RUN mkdir -p /root/.cache/chroma/onnx_models/all-MiniLM-L6-v2 \
    && curl -L --retry 8 --retry-delay 3 --connect-timeout 20 \
        -o /root/.cache/chroma/onnx_models/all-MiniLM-L6-v2/onnx.tar.gz \
        https://chroma-onnx-models.s3.amazonaws.com/all-MiniLM-L6-v2/onnx.tar.gz \
    && python -c "from chromadb.utils.embedding_functions.onnx_mini_lm_l6_v2 import ONNXMiniLM_L6_V2; ONNXMiniLM_L6_V2()(['warmup'])"

COPY *.py ./

EXPOSE 8000
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000", "--log-level", "info"]
