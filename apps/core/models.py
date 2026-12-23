from django.db import models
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
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Empresa'
        verbose_name_plural = 'Empresas'
        ordering = ['name']

    def __str__(self):
        return self.name
