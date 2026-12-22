"""Réglages de production derrière un reverse proxy HTTPS."""

from django.core.exceptions import ImproperlyConfigured

from .base import *

if SECRET_KEY in {"local-development-key-change-me", "replace-with-a-long-random-secret"}:
    raise ImproperlyConfigured("Définissez un SECRET_KEY de production aléatoire dans .env.")
if not ALLOWED_HOSTS:
    raise ImproperlyConfigured("Définissez ALLOWED_HOSTS avant le démarrage en production.")

DEBUG = False
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31_536_000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])
