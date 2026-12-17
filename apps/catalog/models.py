"""Master data shared by every other app. Synced from Snowflake; ``code`` is the natural key."""

from django.core.exceptions import ValidationError
from django.db import models
from simple_history.models import HistoricalRecords


class CatalogItem(models.Model):
    code = models.CharField(max_length=64, unique=True)
    name = models.CharField(max_length=255)
    is_active = models.BooleanField(default=True)

    history = HistoricalRecords(inherit=True)

    class Meta:
        abstract = True
        ordering = ['code']

    def __str__(self):
        return f'{self.code} - {self.name}'


class ProductFamily(CatalogItem):
    description = models.TextField(blank=True)

    class Meta(CatalogItem.Meta):
        verbose_name_plural = 'product families'


class Product(CatalogItem):
    family = models.ForeignKey(ProductFamily, on_delete=models.PROTECT, related_name='products')


class Region(CatalogItem):
    """Market/geographic region where complaints originate."""


class Site(CatalogItem):
    """Manufacturing site."""


class ComplaintCode(CatalogItem):
    """A node in the complaint code hierarchy. Monitors can roll a code up with its descendants."""

    parent = models.ForeignKey(
        'self', on_delete=models.PROTECT, null=True, blank=True, related_name='children'
    )
    description = models.TextField(blank=True)

    def clean(self):
        node = self.parent
        while node is not None:
            if node.pk == self.pk:
                raise ValidationError({'parent': 'A complaint code cannot be its own ancestor.'})
            node = node.parent

    @classmethod
    def expand_ids(cls, codes, include_descendants=True):
        """Return the ids of ``codes`` (instances or ids), plus all their descendants."""
        ids = {getattr(c, 'pk', c) for c in codes}
        if not include_descendants:
            return ids
        frontier = set(ids)
        while frontier:
            frontier = set(
                cls.objects.filter(parent_id__in=frontier).values_list('pk', flat=True)
            ) - ids
            ids |= frontier
        return ids

    def descendant_ids(self, include_self=True):
        ids = self.expand_ids([self.pk])
        return ids if include_self else ids - {self.pk}
