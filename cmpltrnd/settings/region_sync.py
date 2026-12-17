from .dev import *
from .dev import BASE_DIR, DATABASES

INSTALLED_APPS = ['apps.catalog', 'apps.complaints']
MIDDLEWARE = []
ROOT_URLCONF = None
MIGRATION_MODULES = {
    'catalog': 'apps.catalog.migrations.region_sync',
    'complaints': 'apps.complaints.migrations.region_sync',
}

DATABASES = {
    **DATABASES,
    'default': {**DATABASES['default'], 'NAME': BASE_DIR / 'region.sqlite3'},
}
