from decimal import Decimal, ROUND_HALF_UP
from uuid import uuid4
from django.core.validators import MinValueValidator
from django.db import models
from django.core.exceptions import ValidationError


def order_code():
    return 'PED-' + uuid4().hex[:12].upper()


class Order(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'draft', 'Rascunho'
        CONFIRMED = 'confirmed', 'Confirmado'
        CANCELED = 'canceled', 'Cancelado'

    company = models.ForeignKey('core.Company', on_delete=models.PROTECT, related_name='orders')
    kanban_column = models.ForeignKey('core.OrderKanbanColumn',on_delete=models.PROTECT,null=True,blank=True,related_name='orders',verbose_name='Coluna do Kanban')
    code = models.CharField(max_length=20, default=order_code, unique=True, editable=False)
    customer_name = models.CharField('Cliente', max_length=200)
    seller = models.CharField('Vendedor', max_length=150, blank=True)
    project = models.CharField('Projeto (opcional)', max_length=200, blank=True)
    payment_terms = models.CharField('Condição de pagamento', max_length=200, blank=True)
    status = models.CharField('Situação', max_length=20, choices=Status.choices, default=Status.DRAFT)
    freight_amount = models.DecimalField('Valor do frete', max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    freight_details = models.TextField('Informações do frete', blank=True)
    discount = models.DecimalField('Desconto', max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    additional_info = models.TextField('Informações adicionais', blank=True)
    notes = models.TextField('Observações', blank=True)
    products_total = models.DecimalField(max_digits=14, decimal_places=2, default=0, editable=False)
    services_total = models.DecimalField(max_digits=14, decimal_places=2, default=0, editable=False)
    total = models.DecimalField(max_digits=14, decimal_places=2, default=0, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def clean(self):
        super().clean()
        if self.kanban_column_id and self.kanban_column.company_id != self.company_id:
            raise ValidationError({'kanban_column':'A coluna deve pertencer à empresa do pedido.'})

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Pedido'
        verbose_name_plural = 'Pedidos'


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    kind = models.CharField(max_length=10, choices=[('product', 'Produto'), ('service', 'Serviço')])
    description = models.CharField('Descrição', max_length=255)
    quantity = models.DecimalField('Quantidade', max_digits=10, decimal_places=3, default=1, validators=[MinValueValidator(Decimal('0.001'))])
    unit_price = models.DecimalField('Valor unitário', max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(0)])

    @property
    def total(self):
        return (Decimal(self.quantity) * Decimal(self.unit_price)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
