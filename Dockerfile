FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt requirements-prod.txt ./
RUN pip install --no-cache-dir -r requirements-prod.txt
COPY . .
# Valores temporales solo para collectstatic en la construcción; en ejecución se usan las variables reales.
RUN DJANGO_SECRET_KEY=build FIELD_ENCRYPTION_KEY=build python manage.py collectstatic --noinput
RUN useradd -m app && chown -R app /app
USER app
EXPOSE 8000
CMD ["sh", "-c", "python manage.py migrate --noinput && gunicorn gymflow.wsgi:application --bind 0.0.0.0:8000 --workers 3"]
