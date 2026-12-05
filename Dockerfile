FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.txt ./
COPY deploy/requirements.txt ./deploy/
RUN pip install --no-cache-dir -r deploy/requirements.txt

COPY manage.py ./
COPY panel ./panel
RUN python manage.py collectstatic --noinput \
    && chmod -R a+rX /app

USER 10001:10001
RUN python manage.py check && test -r /app/staticfiles/panel/panel.css
ENV DJANGO_SETTINGS_MODULE=panel.rocky_settings
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "--worker-tmp-dir", "/tmp", "--forwarded-allow-ips=", "panel.wsgi:application"]
