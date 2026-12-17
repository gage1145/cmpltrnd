from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models

from .exceptions import ImmutableRecordError, SignatureError


class SignatureMeaning(models.TextChoices):
    AUTHORED = 'authored', 'Authored'
    REVIEWED = 'reviewed', 'Reviewed'
    APPROVED = 'approved', 'Approved'
    CLOSED = 'closed', 'Closed'


class ESignature(models.Model):
    """An electronic signature (Part 11 style): who signed, what it meant, when, and on what.

    Signatures are append-only. Use ``ESignature.sign`` so the signer re-authenticates.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='signatures'
    )
    # Snapshot of the signer's printed name at signing time (the user record may change later).
    signer_name = models.CharField(max_length=255)
    meaning = models.CharField(max_length=20, choices=SignatureMeaning.choices)
    reason = models.TextField(blank=True)
    signed_at = models.DateTimeField(auto_now_add=True)

    content_type = models.ForeignKey(ContentType, on_delete=models.PROTECT)
    object_id = models.PositiveBigIntegerField()
    content_object = GenericForeignKey('content_type', 'object_id')

    class Meta:
        ordering = ['signed_at']
        indexes = [models.Index(fields=['content_type', 'object_id'])]

    def __str__(self):
        return f'{self.signer_name} ({self.get_meaning_display()}) {self.signed_at:%Y-%m-%d %H:%M}'

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ImmutableRecordError('Electronic signatures cannot be modified.')
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ImmutableRecordError('Electronic signatures cannot be deleted.')

    @classmethod
    def sign(cls, user, password, obj, meaning, reason=''):
        """Re-authenticate ``user`` with ``password`` and record a signature on ``obj``."""
        if obj.pk is None:
            raise ValueError('Cannot sign an unsaved object.')
        if not (user.is_active and user.check_password(password)):
            raise SignatureError('Re-authentication failed; signature not applied.')
        return cls.objects.create(
            user=user,
            signer_name=user.get_full_name() or user.get_username(),
            meaning=meaning,
            reason=reason,
            content_type=ContentType.objects.get_for_model(obj),
            object_id=obj.pk,
        )

    @classmethod
    def for_object(cls, obj):
        return cls.objects.filter(
            content_type=ContentType.objects.get_for_model(obj), object_id=obj.pk
        )
