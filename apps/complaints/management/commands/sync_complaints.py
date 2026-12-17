from datetime import datetime
from itertools import chain

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, connections, transaction

from apps.catalog.models import Region
from apps.complaints.models import Complaint

BATCH_SIZE = 1000


def country_key(country):
    return (country or '').strip().casefold()


def as_date(value):
    return value.date() if isinstance(value, datetime) else value


class Command(BaseCommand):
    help = 'Replace the local complaint snapshot with the twelve selected Snowflake columns.'
    requires_migrations_checks = True

    def handle(self, *args, **options):
        if (
            settings.SETTINGS_MODULE != 'cmpltrnd.settings.region_sync'
            or connections['default'].vendor != 'sqlite'
        ):
            raise CommandError('Run sync_complaints with --settings=cmpltrnd.settings.region_sync.')

        with connections['snowflake'].cursor() as cursor:
            cursor.execute(
                """
                SELECT DISTINCT
                    SOURCE_SYSTEM_ID, 
                    VINTAGE_COMPLAINT_NO, 
                    SOURCE_SYSTEM, 
                    ORIGINATOR,
                    DATE_OPENED, 
                    ASSIGNED_TO, 
                    COMPLAINT_OWNER, 
                    EVENT_DESCRIPTION,
                    COUNTRY_OF_EVENT, 
                    EVENT_DATE, 
                    BSC_AWARE_DATE, 
                    PROCEDURE_DATE
                FROM GCMS.PMQA_ANALYTICS_DATAMART.TBL_PMQA_CMPL
                """
            )
            rows = iter(cursor)
            first_row = next(rows, None)
            if first_row is None:
                raise CommandError('Snowflake returned no complaints; the local snapshot was not changed.')
            try:
                with transaction.atomic(using='default'):
                    total, unmatched = self.replace_snapshot(first_row, rows)
            except IntegrityError as exc:
                raise CommandError(
                    'Complaint refresh violated a local constraint (check for duplicate source IDs); '
                    'the previous snapshot was preserved.'
                ) from exc
        self.stdout.write(self.style.SUCCESS(f'Synced {total} complaints; {unmatched} without a Region match.'))

    def replace_snapshot(self, first_row, remaining_rows):
        country_ids = {}
        for iso2, country in Region.objects.using('default').values_list('iso2', 'country'):
            key = country_key(country)
            if key:
                country_ids[key] = None if key in country_ids else iso2
        if not country_ids:
            raise CommandError('Sync regions before refreshing complaints.')

        local = Complaint.objects.using('default')
        local.all().delete()
        batch = []
        unmatched = 0
        for total, row in enumerate(chain((first_row,), remaining_rows), start=1):
            (
                cmpl_id, vintage_id, source, originator, opened, assigned_to, owner,
                description, country, event, aware, procedure,
            ) = row
            if cmpl_id is None or not cmpl_id.strip():
                raise CommandError(f'Missing SOURCE_SYSTEM_ID in source row {total}.')
            region_id = country_ids.get(country_key(country))
            unmatched += region_id is None
            batch.append(Complaint(
                cmpl_id=cmpl_id,
                vintage_cmpl_id=vintage_id,
                source_system=source,
                originator=originator,
                date_opened=as_date(opened),
                assigned_to=assigned_to,
                complaint_owner=owner,
                event_description=description,
                country_of_event_id=region_id,
                event_date=as_date(event),
                aware_date=as_date(aware),
                procedure_date=as_date(procedure),
            ))
            if len(batch) == BATCH_SIZE:
                local.bulk_create(batch)
                batch.clear()
        if batch:
            local.bulk_create(batch)
        return total, unmatched
