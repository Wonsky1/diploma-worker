FROM python:3.11-slim-buster

WORKDIR /app

ARG RABBITMQ_URL
ARG EXCHANGE_NAME
ARG RABBITMQ_PREFETCH_COUNT=10
ARG OLLAMA_BASE_URL=http://host.docker.internal:11434
ARG OLLAMA_MODEL=llama3.1

ENV RABBITMQ_URL=${RABBITMQ_URL}
ENV EXCHANGE_NAME=${EXCHANGE_NAME}
ENV RABBITMQ_PREFETCH_COUNT=${RABBITMQ_PREFETCH_COUNT}
ENV PYTHONUNBUFFERED=1
ENV OLLAMA_BASE_URL=${OLLAMA_BASE_URL}
ENV OLLAMA_MODEL=${OLLAMA_MODEL}

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

RUN python -m spacy download xx_ent_wiki_sm

COPY . .

CMD ["bash", "-c", "python health.py & python main.py"]
