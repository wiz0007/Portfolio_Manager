import importlib
import os
import sys
from unittest import mock

import pytest
from django.core.exceptions import ImproperlyConfigured


def reload_settings_modules():
    for mod_name in list(sys.modules.keys()):
        if mod_name.startswith("config.settings."):
            del sys.modules[mod_name]


def test_production_settings_fails_fast_when_database_url_missing():
    """Verify production settings raises ImproperlyConfigured if DATABASE_URL is missing."""
    with mock.patch.dict(os.environ, {"DATABASE_URL": ""}, clear=False):
        reload_settings_modules()
        with pytest.raises(ImproperlyConfigured) as exc_info:
            importlib.import_module("config.settings.production")
        assert "DATABASE_URL environment variable is required in production" in str(exc_info.value)


def test_production_settings_fails_fast_with_invalid_database_url():
    """Verify production settings raises ImproperlyConfigured if DATABASE_URL is not PostgreSQL."""
    with mock.patch.dict(os.environ, {"DATABASE_URL": "sqlite:///test.db"}, clear=False):
        reload_settings_modules()
        with pytest.raises(ImproperlyConfigured) as exc_info:
            importlib.import_module("config.settings.production")
        assert "must be a valid PostgreSQL connection URL" in str(exc_info.value)


def test_production_settings_succeeds_with_valid_postgres_url():
    """Verify production settings loads properly with valid PostgreSQL URL."""
    valid_pg_url = "postgresql://user:pass@localhost:5432/testdb"
    valid_storage_url = "postgresql://user:pass@remotehost:5432/storagedb"
    with mock.patch.dict(
        os.environ,
        {
            "DATABASE_URL": valid_pg_url,
            "NEON_STORAGE_DATABASE_URL": valid_storage_url,
            "SECRET_KEY": "a-very-secure-production-secret-key-that-is-not-insecure",
            "ALLOWED_HOSTS": "api.portfolio.example.com",
            "EMAIL_BACKEND": "django.core.mail.backends.smtp.EmailBackend",
            "DEFAULT_FROM_EMAIL": "notifications@portfolio.example.com",
            "FRONTEND_BASE_URL": "https://portfolio.example.com",
            "CORS_ALLOWED_ORIGINS": "https://portfolio.example.com",
            "CSRF_TRUSTED_ORIGINS": "https://portfolio.example.com",
            "ADMIN_ALLOWED_EMAILS": "admin@portfolio.example.com",
        },
        clear=False,
    ):
        reload_settings_modules()
        mod = importlib.import_module("config.settings.production")
        assert mod.DEBUG is False
        assert mod.DATABASES["default"]["NAME"] == "testdb"
        assert mod.DATABASES["market_data"]["NAME"] == "storagedb"


def test_asgi_defaults_to_production_and_respects_explicit_settings_module():
    """Verify ASGI entrypoint defaults to production settings and respects explicit env override."""
    env_without_settings = {k: v for k, v in os.environ.items() if k != "DJANGO_SETTINGS_MODULE"}
    with mock.patch("django.core.asgi.get_asgi_application", return_value=mock.sentinel.asgi_app):
        with mock.patch.dict(os.environ, env_without_settings, clear=True):
            sys.modules.pop("config.asgi", None)
            importlib.import_module("config.asgi")
            assert os.environ["DJANGO_SETTINGS_MODULE"] == "config.settings.production"

        with mock.patch.dict(os.environ, {"DJANGO_SETTINGS_MODULE": "config.settings.development"}, clear=False):
            sys.modules.pop("config.asgi", None)
            importlib.import_module("config.asgi")
            assert os.environ["DJANGO_SETTINGS_MODULE"] == "config.settings.development"
    sys.modules.pop("config.asgi", None)


@pytest.mark.parametrize(
    "bad_allowlist",
    [
        "",
        "   ",
        "*@portfolio.example.com",
        "@portfolio.example.com",
        "not-an-email",
        "admin@portfolio.example.com, bad email@portfolio.example.com",
    ],
)
def test_production_settings_rejects_empty_wildcard_or_malformed_admin_allowlist(bad_allowlist):
    """SEC-11: Verify production settings fails fast when ADMIN_ALLOWED_EMAILS is unsafe or empty."""
    valid_pg_url = "postgresql://user:pass@localhost:5432/testdb"
    valid_storage_url = "postgresql://user:pass@remotehost:5432/storagedb"
    with mock.patch.dict(
        os.environ,
        {
            "DATABASE_URL": valid_pg_url,
            "NEON_STORAGE_DATABASE_URL": valid_storage_url,
            "SECRET_KEY": "a-very-secure-production-secret-key-that-is-not-insecure",
            "ALLOWED_HOSTS": "api.portfolio.example.com",
            "EMAIL_BACKEND": "django.core.mail.backends.smtp.EmailBackend",
            "DEFAULT_FROM_EMAIL": "notifications@portfolio.example.com",
            "FRONTEND_BASE_URL": "https://portfolio.example.com",
            "CORS_ALLOWED_ORIGINS": "https://portfolio.example.com",
            "CSRF_TRUSTED_ORIGINS": "https://portfolio.example.com",
            "ADMIN_ALLOWED_EMAILS": bad_allowlist,
        },
        clear=False,
    ):
        reload_settings_modules()
        with pytest.raises(ImproperlyConfigured):
            importlib.import_module("config.settings.production")


@pytest.mark.parametrize(
    "override_key,override_val",
    [
        ("EMAIL_BACKEND", "django.core.mail.backends.locmem.EmailBackend"),
        ("EMAIL_BACKEND", "django.core.mail.backends.dummy.EmailBackend"),
        ("CORS_ALLOWED_ORIGINS", "http://portfolio.example.com"),
        ("CSRF_TRUSTED_ORIGINS", "http://portfolio.example.com"),
    ],
)
def test_production_settings_rejects_non_real_email_and_non_https_origins(override_key, override_val):
    """Ensure staging/production rejects non-SMTP test backends and insecure HTTP origins."""
    env = {
        "DATABASE_URL": "postgresql://user:pass@localhost:5432/testdb",
        "NEON_STORAGE_DATABASE_URL": "postgresql://user:pass@remotehost:5432/storagedb",
        "SECRET_KEY": "a-very-secure-production-secret-key-that-is-not-insecure",
        "ALLOWED_HOSTS": "api.portfolio.example.com",
        "EMAIL_BACKEND": "django.core.mail.backends.smtp.EmailBackend",
        "DEFAULT_FROM_EMAIL": "notifications@portfolio.example.com",
        "FRONTEND_BASE_URL": "https://portfolio.example.com",
        "CORS_ALLOWED_ORIGINS": "https://portfolio.example.com",
        "CSRF_TRUSTED_ORIGINS": "https://portfolio.example.com",
        "ADMIN_ALLOWED_EMAILS": "admin@portfolio.example.com",
        override_key: override_val,
    }
    with mock.patch.dict(os.environ, env, clear=False):
        reload_settings_modules()
        with pytest.raises(ImproperlyConfigured):
            importlib.import_module("config.settings.production")


def test_production_settings_supports_samesite_none_for_cross_origin_staging():
    """Verify cross-origin frontends (e.g. Vercel -> backend host) can opt into SameSite=None with Secure=True."""
    env = {
        "DATABASE_URL": "postgresql://user:pass@localhost:5432/testdb",
        "NEON_STORAGE_DATABASE_URL": "postgresql://user:pass@remotehost:5432/storagedb",
        "SECRET_KEY": "a-very-secure-production-secret-key-that-is-not-insecure",
        "ALLOWED_HOSTS": "api.portfolio.example.com",
        "EMAIL_BACKEND": "django.core.mail.backends.smtp.EmailBackend",
        "DEFAULT_FROM_EMAIL": "notifications@portfolio.example.com",
        "FRONTEND_BASE_URL": "https://portfolio.example.com/",
        "CORS_ALLOWED_ORIGINS": "https://portfolio.example.com/",
        "CSRF_TRUSTED_ORIGINS": "https://portfolio.example.com/",
        "ADMIN_ALLOWED_EMAILS": "admin@portfolio.example.com",
        "SESSION_COOKIE_SAMESITE": "none",
        "CSRF_COOKIE_SAMESITE": "none",
    }
    with mock.patch.dict(os.environ, env, clear=False):
        reload_settings_modules()
        mod = importlib.import_module("config.settings.production")
        assert mod.SESSION_COOKIE_SAMESITE == "None"
        assert mod.CSRF_COOKIE_SAMESITE == "None"
        assert mod.SESSION_COOKIE_SECURE is True
        assert mod.CORS_ALLOWED_ORIGINS == ["https://portfolio.example.com"]
        assert mod.CSRF_TRUSTED_ORIGINS == ["https://portfolio.example.com"]
        assert mod.FRONTEND_BASE_URL == "https://portfolio.example.com"


@pytest.mark.parametrize(
    "quoted_db_url",
    [
        '"postgresql://user:pass@localhost:5432/testdb"',
        "'postgresql://user:pass@localhost:5432/testdb'",
        "psql 'postgresql://user:pass@localhost:5432/testdb'",
    ],
)
def test_production_settings_normalizes_quoted_or_psql_database_urls(quoted_db_url):
    """Ensure accidental quotes or 'psql' CLI prefixes around DB URLs do not fail with UnknownSchemeError."""
    env = {
        "DATABASE_URL": quoted_db_url,
        "NEON_STORAGE_DATABASE_URL": '"postgresql://user:pass@remotehost:5432/storagedb"',
        "SECRET_KEY": "a-very-secure-production-secret-key-that-is-not-insecure",
        "RENDER_EXTERNAL_HOSTNAME": "portfolio-manager.onrender.com",
        "EMAIL_BACKEND": "django.core.mail.backends.smtp.EmailBackend",
        "DEFAULT_FROM_EMAIL": "notifications@portfolio.example.com",
        "FRONTEND_BASE_URL": "https://portfolio.example.com",
        "CORS_ALLOWED_ORIGINS": "https://portfolio.example.com",
        "CSRF_TRUSTED_ORIGINS": "https://portfolio.example.com",
        "ADMIN_ALLOWED_EMAILS": "admin@portfolio.example.com",
    }
    clean_env = {k: v for k, v in os.environ.items() if k != "ALLOWED_HOSTS"}
    clean_env.update(env)
    with mock.patch.dict(os.environ, clean_env, clear=True):
        reload_settings_modules()
        mod = importlib.import_module("config.settings.production")
        assert mod.DATABASES["default"]["NAME"] == "testdb"
        assert mod.DATABASES["market_data"]["NAME"] == "storagedb"
        assert mod.ALLOWED_HOSTS == ["portfolio-manager.onrender.com"]


@pytest.mark.parametrize(
    "placeholder_url",
    [
        "<your primary Neon PostgreSQL URL>",
        "://missing-scheme",
    ],
)
def test_production_settings_rejects_placeholder_or_schemeless_db_url_clearly(placeholder_url):
    """Ensure unreplaced placeholders fail with ImproperlyConfigured rather than dj_database_url UnknownSchemeError."""
    with mock.patch.dict(os.environ, {"DATABASE_URL": placeholder_url}, clear=False):
        reload_settings_modules()
        with pytest.raises(ImproperlyConfigured) as exc_info:
            importlib.import_module("config.settings.production")
        assert "Invalid database URL configuration" in str(exc_info.value)


def test_pg8000_fallback_enables_json_field_support():
    """Verify django_pg8000 fallback sets supports_json_field=True so fields.E180 checks pass."""
    orig_import = __import__

    def fake_import(name, globals=None, locals=None, fromlist=(), level=0):
        if name in ("psycopg", "psycopg2"):
            raise ImportError(f"Simulated Smart App Control block for {name}")
        return orig_import(name, globals, locals, fromlist, level)

    with mock.patch("builtins.__import__", side_effect=fake_import):
        reload_settings_modules()
        mod = importlib.import_module("config.settings.base")
        from django_pg8000.features import DatabaseFeatures as Pg8000Features

        assert mod.DATABASE_ENGINE == "django_pg8000"
        assert Pg8000Features.supports_json_field is True
    reload_settings_modules()
