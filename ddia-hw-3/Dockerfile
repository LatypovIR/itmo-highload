FROM python:3.13-slim
WORKDIR /app
RUN pip install --no-cache-dir confluent-kafka==2.10.1
ENV PYTHONUNBUFFERED=1
COPY *.py ./
