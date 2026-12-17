"""Master data shared by every other app. Synced from Snowflake; ``code`` is the natural key."""

from django.db import models

# class CatalogItem(models.Model):
#     code = models.CharField(max_length=64, unique=True)
#     is_active = models.BooleanField(default=True)

#     history = HistoricalRecords(inherit=True)

#     class Meta:
#         abstract = True
#         ordering = ['code']

#     def __str__(self):
#         return f'{self.code}'


class Region(models.Model):
    iso2 = models.CharField(primary_key=True, max_length=2, unique=True)
    iso3 = models.CharField(max_length=3, unique=True, null=True)
    country = models.CharField(blank=True, unique=True)
    affiliate_site = models.CharField(blank=True, null=True)
    regional_site = models.CharField(blank=True, null=True)
    event_region = models.CharField(max_length=10, blank=True, null=True)

    def __str__(self):
        return self.country or self.iso2 or 'Region'

# class Address(models.Model):
#     state_province = models.CharField(blank=True, null=True)
#     region = models.ForeignKey(Region, blank=True, null=True, on_delete=models.PROTECT)
#     city = models.CharField(blank=True, null=True)
#     address_1 = models.CharField(blank=True, null=True)
#     address_2 = models.CharField(blank=True, null=True)
#     zip = models.CharField(blank=True, null=True)


# class Site(CatalogItem):
#     name = models.CharField(blank=True)
#     region = models.ForeignKey(Region, blank=True, on_delete=models.PROTECT)


# class ProductFamily(CatalogItem):
#     product_family = models.CharField(blank=True, unique=True)
#     division = models.CharField(blank=True, null=True)
#     description = models.TextField(blank=True)

#     class Meta(CatalogItem.Meta):
#         verbose_name_plural = 'product families'


# class Product(CatalogItem):
#     model_number = models.CharField(blank=True, unique=True)
#     product_family = models.ForeignKey(ProductFamily, blank=True, on_delete=models.PROTECT)
#     device_type = models.CharField(blank=True)
#     upn = models.CharField(blank=True, unique=True)
#     capital_equipment = models.BooleanField(default=False)
#     single_use_device = models.BooleanField(default=False)
#     active_implantable = models.BooleanField(default=False)
#     description = models.TextField(blank=True)


# class Facility(CatalogItem):
#     """Facility where complaints originated from"""
#     type = models.CharField(max_length=64, blank=True)
#     region = models.ForeignKey(Region, blank=True, on_delete=models.PROTECT)

#     class Meta(CatalogItem.Meta):
#         verbose_name_plural = 'facilities'


# class Device(CatalogItem):
#     product = models.ForeignKey(Product, blank=True, on_delete=models.PROTECT)
#     serial_number = models.IntegerField(blank=True)
#     plant = models.ForeignKey(Site, blank=True, on_delete=models.PROTECT)
#     batch = models.IntegerField(blank=True)


# class ComplaintCode(CatalogItem):
#     """A node in the complaint code hierarchy. Monitors can roll a code up with its descendants."""

#     class CodeType(models.TextChoices):
#         AR_COMPONENT = 'as_reported_component_code', 'As Reported Component Code'
#         AR_DEVICE = 'as_reported_device_code', 'As Reported Device Code'
#         AR_PATIENT = 'as_reported_patient_code', 'As Reported Patient Code'
#         AR_IMPACT = 'as_reported_impact_code', 'As Reported Impact Code'
#         AA_COMPONENT = 'as_analyzed_component_code', 'As Analyzed Component Code'
#         AA_CODE = 'as_analyzed_code', 'As Analyzed Code'
#         IC_CODE = 'investigation_conclusion_code', 'Investigation Conclusion Code'

#     code_type = models.CharField(choices=CodeType.choices, default=CodeType.AR_COMPONENT)
#     code_description = models.CharField(blank=True)
#     parent = models.ForeignKey('self', on_delete=models.PROTECT, null=True, blank=True, related_name='children')
#     note = models.TextField(blank=True)
    
#     def __str__(self):
#         return f'{self.code}: {self.code_description}'

#     def clean(self):
#         node = self.parent
#         while node is not None:
#             if node.pk == self.pk:
#                 raise ValidationError({'parent': 'A complaint code cannot be its own ancestor.'})
#             node = node.parent

#     @classmethod
#     def expand_ids(cls, codes, include_descendants=True):
#         """Return the ids of ``codes`` (instances or ids), plus all their descendants."""
#         ids = {getattr(c, 'pk', c) for c in codes}
#         if not include_descendants:
#             return ids
#         frontier = set(ids)
#         while frontier:
#             frontier = set(
#                 cls.objects.filter(parent_id__in=frontier).values_list('pk', flat=True)
#             ) - ids
#             ids |= frontier
#         return ids

#     def descendant_ids(self, include_self=True):
#         ids = self.expand_ids([self.pk])
#         return ids if include_self else ids - {self.pk}
