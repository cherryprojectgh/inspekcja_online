from .settings import *


required_env("DJANGO_SECRET_KEY")
required_env("DJANGO_POSTGRES_HOST")
required_env("DJANGO_POSTGRES_DB")

DEBUG = False
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

# The origin is published only on loopback. Cloudflare sets X-Forwarded-Proto.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 3600
X_FRAME_OPTIONS = "DENY"

MIDDLEWARE = [
    MIDDLEWARE[0],
    "whitenoise.middleware.WhiteNoiseMiddleware",
    *MIDDLEWARE[1:],
]
