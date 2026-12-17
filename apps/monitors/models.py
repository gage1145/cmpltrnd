"""Monitor Manager models.

A ``Monitor`` is a stable identity. Its definition lives in ``MonitorVersion`` rows, and
those are immutable once they leave DRAFT:
    draft --approve (e-signature, independent approver)--> approved --> superseded / retired
Editing a monitor means ``Monitor.create_draft()``, which copies the current approved
version. Only the approved version runs. Each ``MonitorRun`` stores the exact input series
it evaluated, so it can be reproduced after later data syncs.

Immutability is enforced in save()/delete() and through m2m_changed. Bulk
``QuerySet.update()``/``delete()`` bypass it, so don't use them on these models.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models.signals import m2m_changed
from django.utils import timezone
from simple_history.models import HistoricalRecords

import trending
from apps.audit.exceptions import ImmutableRecordError
from apps.audit.models import ESignature, SignatureMeaning
from apps.catalog.models import ComplaintCode, Product, ProductFamily
from apps.complaints.models import DenominatorBasis, Granularity, NumeratorBasis


def validate_method_name(value):
    if value not in trending.available_methods():
        raise ValidationError(
            f'Unknown trending method {value!r}. Available: {trending.available_methods()}'
        )


class Monitor(models.Model):
    name = models.CharField(max_length=200, unique=True)
    description = models.TextField(blank=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='owned_monitors'
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    history = HistoricalRecords()

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name

    @property
    def approved_version(self):
        return self.versions.filter(status=MonitorVersion.Status.APPROVED).first()

    @property
    def draft_version(self):
        return self.versions.filter(status=MonitorVersion.Status.DRAFT).first()

    def create_draft(self, user, change_reason, based_on=None):
        """Start a new draft version, copied from ``based_on`` (default: the approved version)."""
        if self.draft_version is not None:
            raise ValidationError(f'{self} already has a draft version.')
        based_on = based_on or self.approved_version
        with transaction.atomic():
            last = self.versions.aggregate(n=models.Max('number'))['n'] or 0
            draft = MonitorVersion(
                monitor=self, number=last + 1, created_by=user, change_reason=change_reason
            )
            if based_on is not None:
                for field in MonitorVersion.COPIED_FIELDS:
                    setattr(draft, field, getattr(based_on, field))
            draft._history_user = user
            draft.save()
            if based_on is not None:
                draft.products.set(based_on.products.all())
                draft.product_families.set(based_on.product_families.all())
                draft.complaint_codes.set(based_on.complaint_codes.all())
                for c in based_on.criteria.all():
                    MonitorCriterion.objects.create(
                        version=draft, method=c.method, params=c.params, order=c.order
                    )
        return draft


class MonitorVersion(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'draft', 'Draft'
        APPROVED = 'approved', 'Approved'
        SUPERSEDED = 'superseded', 'Superseded'
        RETIRED = 'retired', 'Retired'

    # Status changes allowed once a version has left DRAFT.
    LOCKED_TRANSITIONS = {
        (Status.APPROVED, Status.SUPERSEDED),
        (Status.APPROVED, Status.RETIRED),
    }
    # Definition fields copied into a new draft.
    COPIED_FIELDS = (
        'include_code_descendants',
        'granularity',
        'denominator_basis',
        'lookback_periods',
    )
    # Fields that may not change once the version has left DRAFT.
    LOCKED_FIELDS = (
        *COPIED_FIELDS,
        'monitor_id',
        'number',
        'change_reason',
        'created_by_id',
        'approved_by_id',
        'approved_at',
        'approval_signature_id',
    )

    monitor = models.ForeignKey(Monitor, on_delete=models.PROTECT, related_name='versions')
    number = models.PositiveIntegerField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)

    # Scope: complaints for these products (directly or via family) carrying these codes.
    # Explicit through models PROTECT the catalog side, so deleting a product/code can't
    # silently shrink a locked version's scope (auto-created through tables CASCADE).
    products = models.ManyToManyField(
        Product, through='VersionProduct', blank=True, related_name='monitor_versions'
    )
    product_families = models.ManyToManyField(
        ProductFamily, through='VersionProductFamily', blank=True,
        related_name='monitor_versions',
    )
    complaint_codes = models.ManyToManyField(
        ComplaintCode, through='VersionComplaintCode', related_name='monitor_versions'
    )
    include_code_descendants = models.BooleanField(
        default=True, help_text='Roll up child codes under each selected code.'
    )

    granularity = models.CharField(
        max_length=14, choices=Granularity.choices, default=Granularity.MONTH
    )

    numerator_basis = models.CharField(
        max_length=20, choices=NumeratorBasis.choices, default=NumeratorBasis.N_COMPLAINTS
    )

    denominator_basis = models.CharField(
        max_length=14, choices=DenominatorBasis.choices, default=DenominatorBasis.EVENT_DATE
    )
    lookback_periods = models.PositiveSmallIntegerField(
        default=24, help_text='Number of most recent periods passed to the criteria.'
    )

    change_reason = models.TextField(help_text='Why this version was created.')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name='+'
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    approval_signature = models.ForeignKey(
        ESignature, on_delete=models.PROTECT, null=True, blank=True, related_name='+'
    )

    history = HistoricalRecords()

    class Meta:
        ordering = ['monitor', '-number']
        constraints = [
            models.UniqueConstraint(fields=['monitor', 'number'], name='unique_version_number'),
            models.UniqueConstraint(
                fields=['monitor'], condition=models.Q(status='draft'),
                name='one_draft_per_monitor',
            ),
            models.UniqueConstraint(
                fields=['monitor'], condition=models.Q(status='approved'),
                name='one_approved_per_monitor',
            ),
        ]

    def __str__(self):
        return f'{self.monitor} v{self.number} ({self.get_status_display()})'

    @property
    def is_locked(self):
        return self.status != self.Status.DRAFT

    def save(self, *args, **kwargs):
        if not self._state.adding:
            stored = type(self).objects.get(pk=self.pk)
            if stored.status != self.Status.DRAFT:
                changed = [f for f in self.LOCKED_FIELDS if getattr(stored, f) != getattr(self, f)]
                if changed:
                    raise ImmutableRecordError(
                        f'{stored} is locked; cannot change {", ".join(changed)}.'
                    )
                if (
                    stored.status != self.status
                    and (stored.status, self.status) not in self.LOCKED_TRANSITIONS
                ):
                    raise ImmutableRecordError(
                        f'Cannot change status of {stored} to {self.status}.'
                    )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        if self.is_locked:
            raise ImmutableRecordError(f'{self} is locked and cannot be deleted.')
        return super().delete(*args, **kwargs)

    def validate_for_approval(self):
        errors = []
        if not (self.products.exists() or self.product_families.exists()):
            errors.append('Select at least one product or product family.')
        if not self.complaint_codes.exists():
            errors.append('Select at least one complaint code.')
        criteria = list(self.criteria.all())
        if not criteria:
            errors.append('Add at least one criterion.')
        for criterion in criteria:
            try:
                criterion.full_clean()
            except ValidationError as exc:
                errors.extend(f'Criterion {criterion.method}: {m}' for m in exc.messages)
        if errors:
            raise ValidationError(errors)

    def approve(self, user, password, reason=''):
        """Approve this draft with the approver's e-signature, superseding the prior version."""
        if self.status != self.Status.DRAFT:
            raise ValidationError(f'Only draft versions can be approved ({self}).')
        if (
            settings.MONITORS_REQUIRE_INDEPENDENT_APPROVAL
            and user.pk == self.created_by_id
        ):
            raise ValidationError('A version must be approved by someone other than its author.')
        self.validate_for_approval()
        with transaction.atomic():
            signature = ESignature.sign(user, password, self, SignatureMeaning.APPROVED, reason)
            previous = self.monitor.approved_version
            if previous is not None:
                previous.status = self.Status.SUPERSEDED
                previous._history_user = user
                previous.save()
            self.status = self.Status.APPROVED
            self.approved_by = user
            self.approved_at = timezone.now()
            self.approval_signature = signature
            self._history_user = user
            self.save()
        return signature

    def product_ids(self):
        """Ids of products in scope, including those reached through product families."""
        direct = set(self.products.values_list('pk', flat=True))
        via_family = set(
            Product.objects.filter(family__in=self.product_families.all())
            .values_list('pk', flat=True)
        )
        return direct | via_family

    def complaint_code_ids(self):
        return ComplaintCode.expand_ids(
            self.complaint_codes.values_list('pk', flat=True), self.include_code_descendants
        )


class _VersionScope(models.Model):
    version = models.ForeignKey(MonitorVersion, on_delete=models.CASCADE)

    class Meta:
        abstract = True


class VersionProduct(_VersionScope):
    product = models.ForeignKey(Product, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['version', 'product'], name='unique_version_product'),
        ]


class VersionProductFamily(_VersionScope):
    product_family = models.ForeignKey(ProductFamily, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['version', 'product_family'], name='unique_version_product_family'
            ),
        ]


class VersionComplaintCode(_VersionScope):
    complaint_code = models.ForeignKey(ComplaintCode, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['version', 'complaint_code'], name='unique_version_complaint_code'
            ),
        ]


class MonitorCriterion(models.Model):
    """One statistical test applied to the version's series. A run signals if any criterion trips."""

    version = models.ForeignKey(MonitorVersion, on_delete=models.CASCADE, related_name='criteria')
    method = models.CharField(max_length=64, validators=[validate_method_name])
    params = models.JSONField(default=dict, blank=True)
    order = models.PositiveSmallIntegerField(default=0)

    history = HistoricalRecords()

    class Meta:
        ordering = ['version', 'order', 'pk']

    def __str__(self):
        return f'{self.method} {self.params}'

    def clean(self):
        if self.method not in trending.available_methods():
            return  # reported by the field validator
        if not isinstance(self.params, dict):
            raise ValidationError({'params': 'Params must be a JSON object.'})
        try:
            trending.get_method(self.method).resolve_params(self.params)
        except ValueError as exc:
            raise ValidationError({'params': str(exc)}) from exc

    def resolved_params(self):
        return trending.get_method(self.method).resolve_params(self.params)

    def _assert_version_draft(self):
        status = MonitorVersion.objects.filter(pk=self.version_id).values_list('status', flat=True)
        if status and status[0] != MonitorVersion.Status.DRAFT:
            raise ImmutableRecordError('Criteria of a locked monitor version cannot change.')

    def save(self, *args, **kwargs):
        self._assert_version_draft()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        self._assert_version_draft()
        return super().delete(*args, **kwargs)


_VERSION_M2M_FIELDS = ('products', 'product_families', 'complaint_codes')


def _guard_locked_version_m2m(sender, instance, action, reverse, pk_set, field_name, **kwargs):
    if action not in ('pre_add', 'pre_remove', 'pre_clear'):
        return
    locked = MonitorVersion.objects.exclude(status=MonitorVersion.Status.DRAFT)
    if not reverse:
        locked = locked.filter(pk=instance.pk)
    elif pk_set is not None:
        locked = locked.filter(pk__in=pk_set)
    else:
        locked = locked.filter(**{field_name: instance})
    if locked.exists():
        raise ImmutableRecordError('Scope of a locked monitor version cannot change.')


for _name in _VERSION_M2M_FIELDS:
    m2m_changed.connect(
        lambda sender, _f=_name, **kw: _guard_locked_version_m2m(sender, field_name=_f, **kw),
        sender=getattr(MonitorVersion, _name).through,
        weak=False,
        dispatch_uid=f'guard_monitorversion_{_name}',
    )


class MonitorRun(models.Model):
    class Status(models.TextChoices):
        RUNNING = 'running', 'Running'
        SUCCEEDED = 'succeeded', 'Succeeded'
        FAILED = 'failed', 'Failed'

    class Trigger(models.TextChoices):
        SCHEDULED = 'scheduled', 'Scheduled'
        MANUAL = 'manual', 'Manual'
        BACKTEST = 'backtest', 'Backtest'

    version = models.ForeignKey(MonitorVersion, on_delete=models.PROTECT, related_name='runs')
    status = models.CharField(max_length=14, choices=Status.choices, default=Status.RUNNING)
    trigger = models.CharField(max_length=14, choices=Trigger.choices, default=Trigger.SCHEDULED)
    triggered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name='+'
    )
    started_at = models.DateTimeField(default=timezone.now)
    finished_at = models.DateTimeField(null=True, blank=True)
    period_start = models.DateField(null=True, blank=True)
    period_end = models.DateField(null=True, blank=True)
    # The exact series evaluated: {"periods": [...], "counts": [...], "denominators": [...]}
    input_snapshot = models.JSONField(default=dict, blank=True)
    signal = models.BooleanField(default=False)
    error = models.TextField(blank=True)

    class Meta:
        ordering = ['-started_at']
        indexes = [models.Index(fields=['version', '-started_at'])]

    def __str__(self):
        return f'{self.version} run {self.started_at:%Y-%m-%d %H:%M} ({self.status})'

    @property
    def monitor(self):
        return self.version.monitor

    def save(self, *args, **kwargs):
        if (
            self._state.adding
            and self.trigger != self.Trigger.BACKTEST
            and self.version.status != MonitorVersion.Status.APPROVED
        ):
            raise ValidationError('Only the approved version can run; other versions may only '
                                  'be backtested.')
        if not self._state.adding:
            stored_status = type(self).objects.filter(pk=self.pk).values_list('status', flat=True)
            if stored_status and stored_status[0] != self.Status.RUNNING:
                raise ImmutableRecordError('Finished monitor runs cannot be modified.')
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ImmutableRecordError('Monitor runs cannot be deleted.')


class CriterionResult(models.Model):
    run = models.ForeignKey(MonitorRun, on_delete=models.PROTECT, related_name='results')
    criterion = models.ForeignKey(
        MonitorCriterion, on_delete=models.PROTECT, related_name='results'
    )
    signal = models.BooleanField()
    stats = models.JSONField(default=dict, blank=True)
    plot_data = models.JSONField(default=dict, blank=True)
    message = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['run', 'criterion'], name='unique_run_criterion'),
        ]

    def __str__(self):
        return f'{self.criterion.method}: {"signal" if self.signal else "no signal"}'
