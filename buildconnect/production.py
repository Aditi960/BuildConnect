"""Production-only Django settings."""

from .settings import *  # noqa: F403
MIDDLEWARE.insert(
    1,
    'whitenoise.middleware.WhiteNoiseMiddleware'
)


DEBUG = False
SECRET_KEY = required_env('DJANGO_SECRET_KEY')
if len(SECRET_KEY) < 50 or len(set(SECRET_KEY)) < 5 or SECRET_KEY.startswith('django-insecure-'):
    raise ImproperlyConfigured('DJANGO_SECRET_KEY must be a strong, randomly generated key.')

ALLOWED_HOSTS = [host.strip() for host in required_env('DJANGO_ALLOWED_HOSTS').split(',') if host.strip()]
if not ALLOWED_HOSTS or '*' in ALLOWED_HOSTS:
    raise ImproperlyConfigured('DJANGO_ALLOWED_HOSTS must list explicit production hostnames.')

DATABASES = {'default': postgres_database()}

STATIC_ROOT = Path(os.environ.get('DJANGO_STATIC_ROOT', BASE_DIR / 'staticfiles'))
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}
MEDIA_ROOT = Path(required_env('DJANGO_MEDIA_ROOT'))
if MEDIA_ROOT.resolve() == (BASE_DIR / 'media').resolve():
    raise ImproperlyConfigured('Set DJANGO_MEDIA_ROOT to a separate production upload directory.')

SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
if os.environ.get('DJANGO_TRUST_HTTPS_PROXY') == 'True':
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

if (RAZORPAY_KEY_ID or RAZORPAY_KEY_SECRET) and not (
    RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET and RAZORPAY_WEBHOOK_SECRET
):
    raise ImproperlyConfigured('Production Razorpay checkout requires both API keys and a webhook secret.')
