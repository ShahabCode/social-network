FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# اول requirements تا لایه‌ی نصب پکیج‌ها کش بشه
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# CRLF ویندوز -> LF، ساخت کاربر غیر root و پوشه‌های لازم
RUN sed -i 's/\r$//' docker/entrypoint.sh \
    && useradd --create-home --uid 1000 app \
    && mkdir -p /app/images /app/staticfiles \
    && chown -R app:app /app

USER app

EXPOSE 8000

ENTRYPOINT ["sh", "/app/docker/entrypoint.sh"]
CMD ["daphne", "-b", "0.0.0.0", "-p", "8000", "social_network.asgi:application"]
