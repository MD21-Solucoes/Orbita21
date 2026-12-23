from pathlib import Path
from uuid import uuid4
from django.db import models


def catalog_image_path(instance, filename):
    return f'products/{instance.company_id}/{uuid4().hex}{Path(filename).suffix.lower()}'


class CatalogRecord(models.Model):
    company = models.ForeignKey('core.Company', on_delete=models.CASCADE)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        abstract = True


class Product(CatalogRecord):
    UPPERCASE_FIELDS = ('name', 'sku', 'category', 'description', 'unit', 'ncm', 'sped_item', 'merchandise_origin', 'cest', 'ean_gtin')

    def save(self, *args, **kwargs):
        fields = kwargs.get('update_fields')
        for name in self.UPPERCASE_FIELDS:
            if fields is None or name in fields:
                setattr(self, name, (getattr(self, name) or '').upper())
        return super().save(*args, **kwargs)

    name = models.CharField(max_length=180)
    sku = models.CharField(max_length=80, blank=True)
    category = models.CharField(max_length=120, blank=True)
    description = models.TextField(blank=True)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    image = models.ImageField(upload_to=catalog_image_path, blank=True, null=True)

    unit = models.CharField(max_length=20, blank=True)
    ncm = models.CharField(max_length=10, blank=True)
    sped_item = models.CharField(max_length=100, blank=True)
    merchandise_origin = models.CharField(max_length=120, blank=True)
    cest = models.CharField(max_length=7, blank=True)
    ean_gtin = models.CharField(max_length=14, blank=True)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["company", "name"]),
            models.Index(fields=["company", "sku"]),
        ]
        verbose_name = "produto"
        verbose_name_plural = "produtos"

    def __str__(self):
        return self.name


class Service(CatalogRecord):
    name = models.CharField(max_length=180)
    category = models.CharField(max_length=120, blank=True)
    description = models.TextField(blank=True)
    base_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    estimated_hours = models.DecimalField(max_digits=8, decimal_places=2, blank=True, null=True)

    code = models.CharField(max_length=80, blank=True)
    nbs_code = models.CharField(max_length=20, blank=True)
    taxation_type = models.CharField(max_length=120, blank=True)
    municipal_service_code = models.CharField(max_length=80, blank=True)
    iss_rate = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    UPPERCASE_FIELDS = ('name', 'code', 'category', 'description', 'nbs_code', 'taxation_type', 'municipal_service_code')

    def save(self, *args, **kwargs):
        fields = kwargs.get('update_fields')
        for name in self.UPPERCASE_FIELDS:
            if fields is None or name in fields:
                setattr(self, name, (getattr(self, name) or '').upper())
        return super().save(*args, **kwargs)

    class Meta:
        ordering = ["name"]
        indexes = [models.Index(fields=["company", "name"])]
        verbose_name = "servico"
        verbose_name_plural = "servicos"

    def __str__(self):
        return self.name
