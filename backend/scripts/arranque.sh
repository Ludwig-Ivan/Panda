set -e
DATABASE_URL="${DATABASE_URL_MIGRACIONES:-$DATABASE_URL}" python manage.py migrate --noinput
DATABASE_URL="${DATABASE_URL_MIGRACIONES:-$DATABASE_URL}" python manage.py createcachetable
exec gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} \
  --workers 3 --worker-class gthread --threads 4 --timeout 30 --access-logfile -