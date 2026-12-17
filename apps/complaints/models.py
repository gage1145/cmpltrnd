"""Local copy of complaint data. The source system (Snowflake) is the system of record;
rows here are overwritten by sync, so they carry no edit history of their own."""

from django.db import models

from apps.catalog.models import Region


class Complaint(models.Model):
    cmpl_id = models.CharField(primary_key=True)
    vintage_cmpl_id = models.CharField(null=True, blank=True)
    source_system = models.CharField(null=True, blank=True)
    originator = models.CharField(null=True, blank=True)
    date_opened = models.DateField(null=True, blank=True)
    assigned_to = models.CharField(null=True, blank=True)
    complaint_owner = models.CharField(null=True, blank=True)
    event_description = models.TextField(null=True, blank=True)
    country_of_event = models.ForeignKey(Region, on_delete=models.PROTECT, null=True, blank=True)
    event_date = models.DateField(null=True, blank=True)
    aware_date = models.DateField(null=True, blank=True)
    procedure_date = models.DateField(null=True, blank=True)
    # device = models.ForeignKey(Device, on_delete=models.PROTECT)




# from .periods import period_start


# class Granularity(models.TextChoices):
#     DAY = 'day', 'Day'
#     WEEK = 'week', 'Week'
#     MONTH = 'month', 'Month'
#     QUARTER = 'quarter', 'Quarter'
#     YEAR = 'year', 'Year'

# class NumeratorBasis(models.TextChoices):
#         PARENT_SAME_SYS_CMPL = "parent_same_sys_cmpl", "Parent Same System Complaint"
#         N_COMPLAINTS = "n_complaints", "Complaint Count"

# class DenominatorBasis(models.TextChoices):
#     EVENT_DATE = 'event_date', 'Event Date'
#     PATIENT_DATE = 'patient_date', 'Patient Date'
#     CMPL_OPEN_DATE = "cmpl_open_date", "Complaint Opened Date"
#     AWARE_DATE = 'aware_date', 'Aware Date'
#     PRODUCT_AGE = 'product_age', 'Product Age'
#     SHIPPED = 'shipped', 'Units shipped'
#     SOLD = 'sold', 'Units sold'


# class Complaint(models.Model):
#     complaint_number = models.CharField(max_length=64, unique=True)
#     received_date = models.DateField(db_index=True)
#     event_date = models.DateField(null=True, blank=True)
#     product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name='complaints')
#     codes = models.ManyToManyField(
#         ComplaintCode, through='ComplaintCoding', related_name='complaints'
#     )
#     lot_number = models.CharField(max_length=64, blank=True, db_index=True)
#     manufacturing_site = models.ForeignKey(
#         Site, on_delete=models.PROTECT, null=True, blank=True, related_name='complaints'
#     )
#     region = models.ForeignKey(
#         Region, on_delete=models.PROTECT, null=True, blank=True, related_name='complaints'
#     )
#     country = models.CharField(max_length=2, blank=True, help_text='ISO 3166-1 alpha-2')
#     is_reportable = models.BooleanField(
#         default=False, help_text='Reportable to a regulator (e.g. MDR/vigilance).'
#     )
#     # Extra source dimensions available for drill-down in the evaluator.
#     attributes = models.JSONField(default=dict, blank=True)

#     source_updated_at = models.DateTimeField(null=True, blank=True)
#     synced_at = models.DateTimeField(auto_now=True)

#     class Meta:
#         ordering = ['-received_date', 'complaint_number']
#         indexes = [models.Index(fields=['product', 'received_date'])]

#     def __str__(self):
#         return self.complaint_number


# class ComplaintCoding(models.Model):
#     """Assignment of a complaint code to a complaint (a complaint may carry several codes)."""

#     complaint = models.ForeignKey(Complaint, on_delete=models.CASCADE, related_name='codings')
#     code = models.ForeignKey(ComplaintCode, on_delete=models.PROTECT, related_name='codings')
#     is_primary = models.BooleanField(default=False)

#     class Meta:
#         constraints = [
#             models.UniqueConstraint(fields=['complaint', 'code'], name='unique_complaint_code'),
#         ]
#         indexes = [models.Index(fields=['code', 'complaint'])]

#     def __str__(self):
#         return f'{self.complaint_id}:{self.code_id}'


# class Denominator(models.Model):
#     """Exposure volume per product per period (the n in a p-chart)."""

#     product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name='denominators')
#     granularity = models.CharField(
#         max_length=10, choices=Granularity.choices, default=Granularity.MONTH
#     )
#     basis = models.CharField(
#         max_length=14, choices=DenominatorBasis.choices, default=DenominatorBasis.EVENT_DATE
#     )
#     period_start = models.DateField()
#     units = models.PositiveBigIntegerField()
#     synced_at = models.DateTimeField(auto_now=True)

#     class Meta:
#         ordering = ['product', 'granularity', 'period_start']
#         constraints = [
#             models.UniqueConstraint(
#                 fields=['product', 'granularity', 'basis', 'period_start'],
#                 name='unique_denominator_period',
#             ),
#         ]

#     def __str__(self):
#         return f'{self.product.code} {self.granularity} {self.period_start}: {self.units}'

#     def clean(self):
#         if self.period_start and self.granularity:
#             aligned = period_start(self.period_start, self.granularity)
#             if aligned != self.period_start:
#                 raise ValidationError(
#                     {'period_start': f'Must be the start of a {self.granularity} ({aligned}).'}
#                 )


# class SyncRun(models.Model):
#     class Status(models.TextChoices):
#         RUNNING = 'running', 'Running'
#         SUCCEEDED = 'succeeded', 'Succeeded'
#         FAILED = 'failed', 'Failed'

#     source = models.CharField(max_length=64)
#     status = models.CharField(max_length=10, choices=Status.choices, default=Status.RUNNING)
#     started_at = models.DateTimeField(auto_now_add=True)
#     finished_at = models.DateTimeField(null=True, blank=True)
#     window_start = models.DateField(null=True, blank=True)
#     window_end = models.DateField(null=True, blank=True)
#     rows_created = models.PositiveIntegerField(default=0)
#     rows_updated = models.PositiveIntegerField(default=0)
#     error = models.TextField(blank=True)

#     class Meta:
#         ordering = ['-started_at']

#     def __str__(self):
#         return f'{self.source} {self.started_at:%Y-%m-%d %H:%M} ({self.status})'
