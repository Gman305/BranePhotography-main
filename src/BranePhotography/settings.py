"""
Django settings for BranePhotography project.

Adapted for Cloudflare Workers (Python Workers + D1 + Workers Static Assets).
The same file still works locally for `manage.py` commands and `pywrangler dev`.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# Environment access
# ---------------------------------------------------------------------------
# Inside the Workers runtime, vars and secrets live on the `workers.env` object,
# NOT in os.environ. Locally (manage.py, tests, collectstatic) only os.environ
# exists. get_env() reads whichever is available.
try:
    from workers import env as _worker_env
except Exception:  # not running inside the Workers runtime
    _worker_env = None

ON_WORKERS = _worker_env is not None


def get_env(name, default=None):
    """Read a var/secret from the Workers runtime, falling back to os.environ."""
    if ON_WORKERS:
        try:
            value = getattr(_worker_env, name)
        except Exception:
            value = None
        if value is not None:
            return value
    return os.environ.get(name, default)


def env_list(name, default=""):
    """Read a comma-separated environment variable into a list."""
    return [x.strip() for x in (get_env(name, default) or "").split(",") if x.strip()]


def env_bool(name, default="0"):
    return str(get_env(name, default)).strip().lower() in ("1", "true", "yes", "on")


# ---------------------------------------------------------------------------
# Core security
# ---------------------------------------------------------------------------
# Locally DEBUG defaults on. On Workers it defaults off.
# Set DJANGO_DEBUG=0 / 1 to override either way.
DEBUG = env_bool("DJANGO_DEBUG", "0" if ON_WORKERS else "1")

if DEBUG:
    SECRET_KEY = get_env("DJANGO_SECRET_KEY", "django-insecure-dev-only-key")
else:
    # Crashes on startup if the key is missing, instead of running insecurely.
    SECRET_KEY = get_env("DJANGO_SECRET_KEY")
    if not SECRET_KEY:
        raise RuntimeError(
            "DJANGO_SECRET_KEY is not set. Create it with: "
            "uv run pywrangler secret put DJANGO_SECRET_KEY"
        )

# Example: DJANGO_ALLOWED_HOSTS=yourdomain.com,www.yourdomain.com
ALLOWED_HOSTS = env_list(
    "DJANGO_ALLOWED_HOSTS",
    "localhost,127.0.0.1" if DEBUG else "branephr.com,www.branephr.com",
)

# Example: DJANGO_CSRF_TRUSTED_ORIGINS=https://yourdomain.com,https://www.yourdomain.com
CSRF_TRUSTED_ORIGINS = env_list(
    "DJANGO_CSRF_TRUSTED_ORIGINS",
    "" if DEBUG else "https://branephr.com,https://www.branephr.com",
)


# ---------------------------------------------------------------------------
# Application definition
# ---------------------------------------------------------------------------
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'BranePhr',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    # WhiteNoise removed: it serves files from local disk, which does not exist
    # on Workers. Workers Static Assets serves /static/ instead.
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'BranePhotography.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'BranePhotography.wsgi.application'


# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------
# On Workers: D1 through django-cf. The binding name must match the
# d1_databases entry in wrangler.jsonc.
# Locally: plain SQLite, so manage.py commands keep working.
if ON_WORKERS:
    DATABASES = {
        'default': {
            'ENGINE': 'django_cf.db.backends.d1',
            'CLOUDFLARE_BINDING': 'DB',
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': get_env('DJANGO_DB_PATH', str(BASE_DIR.parent / 'db.sqlite3')),
        }
    }

# NOTE: the D1 backend does not support transactions. @transaction.atomic is a
# no-op and rollback will not work. Audit any code that depends on it.


# ---------------------------------------------------------------------------
# Password validation
# ---------------------------------------------------------------------------
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]


# ---------------------------------------------------------------------------
# Internationalization
# ---------------------------------------------------------------------------
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True


# ---------------------------------------------------------------------------
# Static files (CSS, JS, admin assets)
# ---------------------------------------------------------------------------
STATIC_URL = '/static/'

# collectstatic copies everything here. Wrangler uploads this directory as
# Workers Static Assets (see the "assets" block in wrangler.jsonc).
STATIC_ROOT = BASE_DIR / 'public' / 'static'

# If you keep your own files in a "static" folder at the project root
# (for example the favicon), Django still finds them.
_static_src = BASE_DIR / 'static'
STATICFILES_DIRS = [_static_src] if _static_src.exists() else []

# On Workers, uploads go to R2 through the MEDIA_BUCKET binding.
# Locally, they still go to ./images on disk.
if ON_WORKERS:
    STORAGES = {
        'default': {'BACKEND': 'BranePhr.storage.R2Storage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    }
else:
    STORAGES = {
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    }


# ---------------------------------------------------------------------------
# Media (uploaded photos and Signature.png)
# ---------------------------------------------------------------------------
# Workers has no persistent local filesystem, so uploads go to R2.
# R2_PUBLIC_BASE_URL is the public hostname or r2.dev URL for the bucket.
# Example: https://media.branephr.com
R2_PUBLIC_BASE_URL = get_env('R2_PUBLIC_BASE_URL', 'https://media.branephr.com')

if ON_WORKERS:
    # Carousel.image / Images.image use upload_to='images/', so keys look like
    # images/photo.jpg and resolve to <R2_PUBLIC_BASE_URL>/images/photo.jpg
    MEDIA_URL = R2_PUBLIC_BASE_URL.rstrip('/') + '/'
    MEDIA_ROOT = None
else:
    MEDIA_URL = '/images/'
    MEDIA_ROOT = Path(get_env('DJANGO_MEDIA_ROOT', str(BASE_DIR.parent / 'images')))



# ---------------------------------------------------------------------------
# Sessions
# ---------------------------------------------------------------------------
# Signed-cookie sessions avoid a database round-trip on every request.
SESSION_ENGINE = 'django.contrib.sessions.backends.signed_cookies'


# ---------------------------------------------------------------------------
# HTTPS / cookie hardening (only when DEBUG is off)
# ---------------------------------------------------------------------------
if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    # Start small. Raise this once you're sure HTTPS works everywhere.
    SECURE_HSTS_SECONDS = 3600

    if ON_WORKERS:
        # Cloudflare terminates TLS at the edge, so the request already arrives
        # over HTTPS. Use the zone's "Always Use HTTPS" setting for redirects
        # rather than a Django-level redirect, which can loop.
        SECURE_SSL_REDIRECT = False
    else:
        # Most hosts and reverse proxies send this header. If you get a redirect
        # loop, your proxy isn't sending it: set DJANGO_SSL_REDIRECT=0.
        SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
        SECURE_SSL_REDIRECT = env_bool('DJANGO_SSL_REDIRECT', '1')


# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
