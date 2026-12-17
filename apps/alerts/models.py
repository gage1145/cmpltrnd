"""Signal records and their review lifecycle.

    open --start_review--> under_review --escalate--> escalated --close--> closed
                                        \\----------------close-------------/
At most one non-closed signal exists per monitor. New tripped runs attach to it instead of
opening duplicates. Closing requires a justification and an e-signature. Closed is terminal:
if a later run trips, it opens a new signal.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone
from simple_history.models import HistoricalRecords

from apps.audit.exceptions import ImmutableRecordError
from apps.audit.models import ESignature, SignatureMeaning
from apps.monitors.models import Monitor, MonitorRun


class Signal(models.Model):
    class Status(models.TextChoices):
        OPEN = 'open', 'Open'
        UNDER_REVIEW = 'under_review', 'Under review'
        ESCALATED = 'escalated', 'Escalated'
        CLOSED = 'closed', 'Closed'

    class ClosureReason(models.TextChoices):
        NOT_CONFIRMED = 'not_confirmed', 'Not confirmed (statistical artifact)'
        DATA_ERROR = 'data_error', 'Data error'
        EXISTING_ACTION = 'existing_action', 'Covered by existing CAPA/investigation'
        CAPA = 'capa', 'Addressed by CAPA'
        OTHER = 'other', 'Other'

    TRANSITIONS = {
        Status.OPEN: {Status.UNDER_REVIEW},
        Status.UNDER_REVIEW: {Status.ESCALATED, Status.CLOSED},
        Status.ESCALATED: {Status.CLOSED},
    }

    monitor = models.ForeignKey(Monitor, on_delete=models.PROTECT, related_name='signals')
    runs = models.ManyToManyField(MonitorRun, related_name='signals')
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.OPEN)
    opened_at = models.DateTimeField(default=timezone.now)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True,
        related_name='assigned_signals',
    )
    capa_reference = models.CharField(max_length=64, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    closure_reason = models.CharField(max_length=20, choices=ClosureReason.choices, blank=True)
    justification = models.TextField(blank=True)
    closure_signature = models.ForeignKey(
        ESignature, on_delete=models.PROTECT, null=True, blank=True, related_name='+'
    )

    history = HistoricalRecords()

    class Meta:
        ordering = ['-opened_at']
        constraints = [
            models.UniqueConstraint(
                fields=['monitor'], condition=~models.Q(status='closed'),
                name='one_active_signal_per_monitor',
            ),
        ]

    def __str__(self):
        return f'Signal #{self.pk} {self.monitor} ({self.get_status_display()})'

    @classmethod
    def record(cls, run):
        """Attach a tripped run to the monitor's active signal, opening one if needed.

        Returns the signal, or None if the run did not trip or is a backtest.
        """
        if not run.signal or run.trigger == MonitorRun.Trigger.BACKTEST:
            return None
        monitor = run.version.monitor
        with transaction.atomic():
            signal = cls.objects.filter(monitor=monitor).exclude(status=cls.Status.CLOSED).first()
            if signal is None:
                signal = cls.objects.create(monitor=monitor, opened_at=run.started_at)
            signal.runs.add(run)
        return signal

    def save(self, *args, **kwargs):
        if not self._state.adding:
            stored = type(self).objects.filter(pk=self.pk).values_list('status', flat=True)
            if stored and stored[0] == self.Status.CLOSED:
                raise ImmutableRecordError('Closed signals cannot be modified.')
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ImmutableRecordError('Signals cannot be deleted.')

    def _check_transition(self, to):
        if to not in self.TRANSITIONS.get(self.status, set()):
            raise ValidationError(
                f'Cannot move a signal from {self.get_status_display()} to '
                f'{self.Status(to).label}.'
            )

    def _save_as(self, user):
        self._history_user = user
        self.save()

    def start_review(self, user, assignee=None):
        self._check_transition(self.Status.UNDER_REVIEW)
        self.status = self.Status.UNDER_REVIEW
        self.assigned_to = assignee or self.assigned_to or user
        self._save_as(user)

    def escalate(self, user, capa_reference):
        self._check_transition(self.Status.ESCALATED)
        if not capa_reference.strip():
            raise ValidationError('A CAPA or investigation reference is required to escalate.')
        self.status = self.Status.ESCALATED
        self.capa_reference = capa_reference.strip()
        self._save_as(user)

    def close(self, user, password, reason, justification):
        self._check_transition(self.Status.CLOSED)
        if reason not in self.ClosureReason.values:
            raise ValidationError(f'Invalid closure reason {reason!r}.')
        if not justification.strip():
            raise ValidationError('A justification is required to close a signal.')
        if reason == self.ClosureReason.CAPA and not self.capa_reference:
            raise ValidationError('Escalate with a CAPA reference before closing as CAPA.')
        with transaction.atomic():
            signature = ESignature.sign(
                user, password, self, SignatureMeaning.CLOSED, reason=justification
            )
            self.status = self.Status.CLOSED
            self.closed_at = timezone.now()
            self.closure_reason = reason
            self.justification = justification.strip()
            self.closure_signature = signature
            self._save_as(user)
        return signature


class SignalNote(models.Model):
    """Append-only review notes on a signal."""

    signal = models.ForeignKey(Signal, on_delete=models.PROTECT, related_name='notes')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f'Note by {self.author} on {self.signal}'

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ImmutableRecordError('Signal notes cannot be edited.')
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ImmutableRecordError('Signal notes cannot be deleted.')
