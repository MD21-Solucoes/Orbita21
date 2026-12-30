from django.conf import settings
from django.db import models


class TaxCalculationRule(models.Model):
    TAXES = [('icms','ICMS'), ('icms_st','ICMS-ST'), ('ipi','IPI'), ('pis','PIS'), ('cofins','COFINS'), ('ibs','IBS'), ('cbs','CBS'), ('is','Imposto Seletivo'), ('fcp','FCP'), ('difal','DIFAL'), ('outro','Outro')]
    STATUSES = [('draft','Rascunho'), ('active','Ativa'), ('inactive','Inativa')]
    REGIMES = [('simples','Simples Nacional'), ('mei','MEI'), ('presumido','Lucro presumido'), ('real','Lucro real'), ('outros','Outros')]
    OPERATIONS = [('out','Saída'), ('in','Entrada')]
    RECIPIENTS = [('contributor','Contribuinte'), ('non_contributor','Não contribuinte')]
    company = models.ForeignKey('core.Company', on_delete=models.CASCADE, related_name='tax_calculation_rules')
    name = models.CharField('Nome da regra', max_length=150)
    tax = models.CharField('Tributo', max_length=15, choices=TAXES, blank=True, default='')
    tax_configurations = models.JSONField(default=dict, blank=True)
    status = models.CharField('Situação', max_length=10, choices=STATUSES, default='draft')
    description = models.TextField('Descrição', blank=True)
    valid_from = models.DateField('Início da vigência', blank=True, null=True)
    valid_until = models.DateField('Fim da vigência', blank=True, null=True)
    tax_regime = models.CharField('Regime tributário', max_length=20, blank=True, choices=REGIMES)
    origin_state = models.CharField('UF de origem', max_length=2, blank=True)
    destination_state = models.CharField('UF de destino', max_length=2, blank=True)
    operation = models.CharField('Tipo de operação', max_length=3, blank=True, choices=OPERATIONS)
    recipient = models.CharField('Perfil do destinatário', max_length=20, blank=True, choices=RECIPIENTS)
    application_scope = models.CharField('Aplicar regra por', max_length=12, choices=[('all','Todos os produtos'),('product','Produtos selecionados'),('family','Famílias de produtos'),('ncm','NCM'),('combined','Critérios anteriores combinados')], default='all')
    product_ids = models.JSONField(default=list, blank=True)
    product_families = models.JSONField(default=list, blank=True)
    product_family = models.CharField('Família de produto', max_length=120, blank=True)
    cfops = models.CharField('CFOPs', max_length=400, blank=True)
    ncms = models.CharField('NCMs', max_length=200000, blank=True)
    product = models.ForeignKey('core.Product', on_delete=models.PROTECT, blank=True, null=True, related_name='tax_calculation_rules')
    fiscal_code = models.CharField('CST / CSOSN', max_length=3, blank=True)
    classification = models.CharField('Classificação tributária (cClassTrib)', max_length=6, blank=True)
    calculation_mode = models.CharField('Modo de cálculo', max_length=10, choices=[('guided','Guiado'), ('advanced','Avançado')], default='guided')
    calculation_type = models.CharField('Forma de tributação', max_length=10, choices=[('percentage','Percentual'), ('unit','Valor por unidade')], default='percentage')
    include_freight = models.BooleanField('Somar frete à base', default=True)
    include_insurance = models.BooleanField('Somar seguro à base', default=True)
    include_other = models.BooleanField('Somar outras despesas à base', default=True)
    subtract_discount = models.BooleanField('Subtrair desconto da base', default=True)
    rate = models.DecimalField('Alíquota (%)', max_digits=12, decimal_places=6, default=0)
    reduction = models.DecimalField('Redução da base (%)', max_digits=9, decimal_places=6, default=0)
    unit_amount = models.DecimalField('Valor por unidade (R$)', max_digits=16, decimal_places=6, default=0)
    base_formula = models.CharField('Fórmula da base', max_length=500, blank=True)
    amount_formula = models.CharField('Fórmula do imposto', max_length=500, blank=True)
    version = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name', 'pk']
        indexes = [models.Index(fields=['company','status','tax'], name='tax_rule_company_status_idx')]

    def __str__(self):
        return self.name


class TaxRuleRevision(models.Model):
    rule = models.ForeignKey(TaxCalculationRule, on_delete=models.CASCADE, related_name='revisions')
    version = models.PositiveIntegerField()
    snapshot = models.JSONField()
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-version']
        constraints = [models.UniqueConstraint(fields=['rule','version'], name='tax_rule_revision_unique')]
