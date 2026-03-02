FROM python:3.11-slim

WORKDIR /app

COPY enclave/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY enclave/ .

EXPOSE 8080

# NEAR.AI configuration — override at app creation via Nova env vars
ENV IN_ENCLAVE=true
ENV NEAR_AI_BASE_URL=https://cloud-api.near.ai/v1
ENV NEAR_AI_API_KEY=""
ENV NEAR_AI_DEFAULT_MODEL=deepseek-ai/DeepSeek-V3.1

CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port 8080"]
