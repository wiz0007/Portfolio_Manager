"""
ASGI config for Portfolio Manager.

Settings module selection:
- Production ASGI deployment: DJANGO_SETTINGS_MODULE=config.settings.production (default)
- Local development ASGI: explicitly set DJANGO_SETTINGS_MODULE=config.settings.development
- Local WSGI dev server (manage.py runserver): defaults to config.settings.development
"""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.production')
application = get_asgi_application()

