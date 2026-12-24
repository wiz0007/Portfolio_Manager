import os

from .base import *
from .base import _parse_database_url

DEBUG = False
TESTING = True

test_db_url = os.getenv('CI_TEST_DATABASE_URL')
test_market_db_url = os.getenv('CI_TEST_MARKET_DATA_DATABASE_URL') or os.getenv('NEON_STORAGE_DATABASE_URL')

if test_db_url:
    parsed_default = _parse_database_url(test_db_url)

    DATABASES = {
        'default': parsed_default,
    }

    if test_market_db_url:
        DATABASES['market_data'] = _parse_database_url(test_market_db_url)
    else:
        # If secondary URL not provided in CI, create separate test database on default connection
        market_clone = dict(parsed_default)
        market_clone['TEST'] = {'NAME': 'test_market_data_db'}
        DATABASES['market_data'] = market_clone
else:
    # Isolated in-memory SQLite for local test runs across both databases
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': ':memory:',
        },
        'market_data': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': ':memory:',
        },
    }

PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.MD5PasswordHasher',
]

# Isolate test runs from any local REDIS_URL configured in backend/.env.
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'portfolio-manager-test-cache',
    }
}

REST_FRAMEWORK = {
    **REST_FRAMEWORK,
    'DEFAULT_THROTTLE_RATES': {
        **REST_FRAMEWORK.get('DEFAULT_THROTTLE_RATES', {}),
        'anon': '1000/minute',
        'user': '1000/minute',
        'auth': '1000/minute',
        'ai_explain': '1000/minute',
    },
}
