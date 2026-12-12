FROM python:3.12-slim
WORKDIR /app
COPY bot.py .
ENV PYTHONUNBUFFERED=1 TZ=Asia/Taipei BOT_HOME=/app/bot-home
USER 1000
CMD ["python3", "bot.py", "telegram"]
