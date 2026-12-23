from django.db import models


class FiscalCode(models.Model):
    class Kind(models.TextChoices):
        NCM = 'ncm', 'NCM'
        CEST = 'cest', 'CEST'
        CFOP = 'cfop', 'CFOP'
    kind = models.CharField('Tipo', max_length=4, choices=Kind.choices)
    code = models.CharField('Código', max_length=32)
    description = models.TextField('Descrição', blank=True)
    ncm_references = models.JSONField('Referências NCM/SH', default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ['code', 'pk']
        constraints = [models.UniqueConstraint(fields=['kind','code'], name='fiscal_kind_code')]
    def __str__(self):
        return self.code


class FiscalCatalogLock(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(id=1), name='fiscal_catalog_singleton')]
