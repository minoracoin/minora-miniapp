FROM python:3.12-slim
WORKDIR /app
COPY . /app
RUN mkdir -p /data
ENV PORT=8080 DB_PATH=/data/minora.db DEMO_MODE=0 BOT_USERNAME=MinoraCoinBot
EXPOSE 8080
CMD ["python3", "server.py"]
