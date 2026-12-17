import re

from django.core.management.base import BaseCommand, CommandError
from django.db import connections, transaction

from apps.catalog.models import Region


class Command(BaseCommand):
    help = 'Sync Snowflake country codes, names, sites, and event regions into the local Region table.'
    requires_migrations_checks = True

    def handle(self, *args, **options):
        regions = self.read_regions()
        with transaction.atomic(using='default'):
            for iso2, defaults in sorted(regions.items()):
                Region.objects.using('default').update_or_create(
                    iso2=iso2,
                    defaults=defaults,
                )
        self.stdout.write(self.style.SUCCESS(f'Synced {len(regions)} country records.'))

    def read_regions(self):
        regions = {}
        iso3_codes = set()
        event_region_max_length = Region._meta.get_field('event_region').max_length
        with connections['snowflake'].cursor() as cursor:
            cursor.execute(
                """
                SELECT DISTINCT
                    COUNTRY_ISO2_CHAR,
                    COUNTRY_ISO3_CHAR,
                    GCMS_COUNTRY_NAME,
                    AFFILIATE_SITE,
                    REGIONAL_SITE,
                    EVENT_REGION
                FROM GCMS.PMQA_REFERENCE.GCMS_COUNTRY_REGION_LISTING
                """
            )
            for row_number, row in enumerate(cursor, start=1):
                source_iso2, source_iso3, country, affiliate_site, regional_site, event_region = row
                iso2 = (source_iso2 or '').strip().upper()
                iso3 = (source_iso3 or '').strip().upper()
                if not re.fullmatch(r'[A-Z]{2}', iso2):
                    raise CommandError(f'Invalid ISO alpha-2 code in source row {row_number}.')
                if not re.fullmatch(r'[A-Z]{3}', iso3):
                    raise CommandError(f'Invalid ISO alpha-3 code for {iso2} in source row {row_number}.')
                if iso2 in regions:
                    raise CommandError(f'Duplicate ISO alpha-2 code: {iso2}.')
                if iso3 in iso3_codes:
                    raise CommandError(f'Duplicate ISO alpha-3 code: {iso3}.')
                if event_region is not None and len(event_region) > event_region_max_length:
                    raise CommandError(
                        f'EVENT_REGION for {iso2} exceeds the local limit of '
                        f'{event_region_max_length} characters.'
                    )
                iso3_codes.add(iso3)
                regions[iso2] = {
                    'iso3': iso3,
                    'country': country or '',
                    'affiliate_site': affiliate_site,
                    'regional_site': regional_site,
                    'event_region': event_region,
                }
        if not regions:
            raise CommandError('Snowflake returned no country records.')
        return regions
