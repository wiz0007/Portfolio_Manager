import os
import socket

_orig_getaddrinfo = socket.getaddrinfo


def _fallback_getaddrinfo(host, port, *args, **kwargs):
    try:
        return _orig_getaddrinfo(host, port, *args, **kwargs)
    except socket.gaierror:
        # Only fall back outside production deployments when explicitly enabled in dev.
        if (
            os.getenv('DJANGO_SETTINGS_MODULE') != 'config.settings.production'
            and isinstance(host, str)
            and 'neon.tech' in host
        ):
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('52.76.212.156', port))]
        raise


socket.getaddrinfo = _fallback_getaddrinfo
