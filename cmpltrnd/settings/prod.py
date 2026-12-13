from .base import *  # noqa: F403
from .base import env_list, os

# Required in production: fail fast if missing.
SECRET_KEY = os.environ['DJANGO_SECRET_KEY']
DEBUG = False
ALLOWED_HOSTS = env_list('DJANGO_ALLOWED_HOSTS')

SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_CONTENT_TYPE_NOSNIFF = True
