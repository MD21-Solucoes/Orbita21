from django.db import models


class OrderSettings(models.Model):
    company = models.OneToOneField('core.Company', on_delete=models.CASCADE, related_name='order_settings')
    next_number = models.PositiveBigIntegerField('Próximo número de pedido', default=1)


class PaymentCondition(models.Model):
    company = models.ForeignKey('core.Company', on_delete=models.CASCADE)
    name = models.CharField('Condição de pagamento', max_length=180)
    class Meta:
        ordering = ['name', 'pk']
        constraints = [models.UniqueConstraint(fields=['company','name'], name='order_payment_company_name')]
    def __str__(self):
        return self.name
