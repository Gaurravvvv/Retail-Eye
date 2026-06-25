#!/bin/bash

# Exit immediately if a command exits with a non-zero status.
set -e

echo "--> Waiting for database connection..."
python -c "
import socket
import time
import os

host = os.environ.get('DB_HOST', 'db')
port = int(os.environ.get('DB_PORT', 5432))

while True:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(1)
        s.connect((host, port))
        s.close()
        print(f'Database {host}:{port} is reachable.')
        break
    except socket.error:
        print(f'Waiting for database {host}:{port}...')
        time.sleep(1)
"

echo "--> Applying database migrations..."
python manage.py makemigrations
python manage.py migrate

echo "--> Checking/Creating superuser..."
# This Python script checks if the user exists. If not, it creates one.
python manage.py shell -c "
from django.contrib.auth import get_user_model;
User = get_user_model();
username = '$DJANGO_SUPERUSER_USERNAME';
email = '$DJANGO_SUPERUSER_EMAIL';
password = '$DJANGO_SUPERUSER_PASSWORD';

if not User.objects.filter(username=username).exists():
    print(f'Creating superuser: {username}');
    User.objects.create_superuser(username, email, password);
else:
    print(f'Superuser {username} already exists.');
"

echo "--> Starting server..."
exec "$@"
