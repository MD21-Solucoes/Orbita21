from django.db import models

class OrderKanbanColumn(models.Model):
    company = models.ForeignKey('core.Company',on_delete=models.CASCADE,related_name='order_kanban_columns')
    name = models.CharField('Nome da coluna',max_length=100)
    score = models.PositiveIntegerField('Pontuação', default=0)
    position = models.PositiveIntegerField('Posição',default=1)
    class Meta:
        ordering = ['position','pk']
        constraints = [models.UniqueConstraint(fields=['company','name'],name='unique_order_column_company_name')]
        verbose_name = 'Coluna do Kanban de pedidos'
        verbose_name_plural = 'Colunas do Kanban de pedidos'
    def __str__(self):
        return self.name
