from django.db import models
from .tax_rule_models import TaxCalculationRule, TaxRuleRevision
from .private_storage import certificate_storage, certificate_path
from .fiscal_models import FiscalCode, FiscalCatalogLock
from .catalog_models import Product, Service
from .order_models import Order, OrderItem
from .commercial_settings_models import OrderSettings, PaymentCondition
from .kanban_models import OrderKanbanColumn
from .customer_models import Customer, Contact, CustomerGroup, CustomerTag, Salesperson, CustomerStatus, CustomerSegment


class Company(models.Model):
    name = models.CharField('Nome fantasia', max_length=120)
    legal_name = models.CharField('Razão social', max_length=200, blank=True)
    tax_id = models.CharField('CNPJ', max_length=18, blank=True)
    postal_code = models.CharField('CEP', max_length=9, blank=True)
    address_line = models.CharField('Endereço', max_length=200, blank=True)
    street_number = models.CharField('Número', max_length=20, blank=True)
    complement = models.CharField('Complemento', max_length=100, blank=True)
    neighborhood = models.CharField('Bairro', max_length=100, blank=True)
    city = models.CharField('Cidade', max_length=100, blank=True)
    state = models.CharField('UF', max_length=2, blank=True)
    tax_regime = models.CharField('Regime tributário', max_length=20, blank=True, choices=[('simples','Simples Nacional'),('mei','MEI'),('presumido','Lucro presumido'),('real','Lucro real'),('outros','Outros')])
    state_registration = models.CharField('Inscrição estadual', max_length=30, blank=True)
    municipal_registration = models.CharField('Inscrição municipal', max_length=30, blank=True)
    main_cnae = models.CharField('CNAE principal', max_length=9, blank=True)
    certificate = models.FileField('Certificado digital A1', storage=certificate_storage, upload_to=certificate_path, blank=True)
    certificate_uploaded_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Empresa'
        verbose_name_plural = 'Empresas'
        ordering = ['name']

    def __str__(self):
        return self.name
