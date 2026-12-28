from uuid import uuid4
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models


class CustomerGroup(models.Model):
    company = models.ForeignKey('core.Company', on_delete=models.CASCADE)
    name = models.CharField(max_length=120)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['company', 'name'], name='customer_group_company_name')]
    def __str__(self):
        return self.name


class Salesperson(models.Model):
    email = models.EmailField('E-mail', blank=True)
    phone = models.CharField('Telefone', max_length=30, blank=True)
    company = models.ForeignKey('core.Company', on_delete=models.CASCADE)
    name = models.CharField(max_length=150)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['company', 'name'], name='salesperson_company_name')]
    def __str__(self):
        return self.name


class CustomerTag(models.Model):
    color = models.CharField('Cor', max_length=7, default='#D3AF37')
    company = models.ForeignKey('core.Company', on_delete=models.CASCADE)
    name = models.CharField(max_length=80)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['company', 'name'], name='customer_tag_company_name')]
    def __str__(self):
        return self.name


class Customer(models.Model):
    company = models.ForeignKey('core.Company', on_delete=models.PROTECT, related_name='customers')
    sync_id = models.UUIDField(default=uuid4, unique=True, editable=False)
    customer_type = models.CharField('Tipo de pessoa', max_length=20, choices=[('company', 'Pessoa jurídica'), ('person', 'Pessoa física')], default='company')
    name = models.CharField('Razão social / Nome', max_length=180)
    trading_name = models.CharField('Nome fantasia', max_length=180, blank=True)
    suggested_name = models.CharField('Nome sugerido', max_length=180, blank=True)
    tax_id = models.CharField('CNPJ/CPF', max_length=32, blank=True, db_index=True)
    state_registration = models.CharField('Inscrição estadual', max_length=30, blank=True)
    municipal_registration = models.CharField('Inscrição municipal', max_length=30, blank=True)
    suframa_registration = models.CharField('Inscrição SUFRAMA', max_length=20, blank=True)
    tax_contributor = models.CharField('Contribuinte do ICMS', max_length=20, choices=[('contributor','Contribuinte'),('non_contributor','Não contribuinte')], default='non_contributor')
    fiscal_notes = models.TextField('Observações fiscais para a NF-e', blank=True, max_length=4000)
    fiscal_notes_on_invoice = models.BooleanField('Incluir observações fiscais na NF-e', default=True)
    email = models.EmailField('E-mail', blank=True)
    phone = models.CharField('Telefone', max_length=30, blank=True)
    whatsapp = models.CharField('WhatsApp', max_length=30, blank=True)
    website = models.URLField('Site', blank=True)
    linkedin = models.URLField('LinkedIn', blank=True)
    instagram = models.URLField('Instagram', blank=True)
    lead_source = models.CharField('Origem do lead', max_length=120, blank=True)
    segment = models.CharField('Segmento', max_length=120, blank=True)
    salesperson = models.ForeignKey(Salesperson, verbose_name='Vendedor responsável', on_delete=models.SET_NULL, blank=True, null=True)
    group = models.ForeignKey(CustomerGroup, verbose_name='Grupo', on_delete=models.SET_NULL, blank=True, null=True)
    tags = models.ManyToManyField(CustomerTag, blank=True)
    status = models.CharField('Status', max_length=80, default='Ativo')
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    postal_code = models.CharField('CEP', max_length=20, blank=True)
    address_line = models.CharField('Endereço', max_length=255, blank=True)
    street_number = models.CharField('Número', max_length=30, blank=True)
    complement = models.CharField('Complemento', max_length=120, blank=True)
    neighborhood = models.CharField('Bairro', max_length=120, blank=True)
    city = models.CharField('Cidade', max_length=120, blank=True)
    state = models.CharField('Estado', max_length=80, blank=True)
    latitude = models.DecimalField('Latitude', max_digits=9, decimal_places=6, blank=True, null=True, validators=[MinValueValidator(-90), MaxValueValidator(90)])
    longitude = models.DecimalField('Longitude', max_digits=9, decimal_places=6, blank=True, null=True, validators=[MinValueValidator(-180), MaxValueValidator(180)])
    notes = models.TextField('Observações', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ['name']
        constraints = [models.UniqueConstraint(fields=['company', 'tax_id'], condition=~models.Q(tax_id=''), name='customer_company_document')]
        indexes = [models.Index(fields=['company', 'name'])]
    def __str__(self):
        return self.suggested_name or self.trading_name or self.name
    def save(self, *args, **kwargs):
        self.state_registration = self.state_registration.strip()
        if not self.state_registration:
            self.tax_contributor = 'non_contributor'
            if kwargs.get('update_fields'):
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'tax_contributor'}
        return super().save(*args, **kwargs)
    @property
    def formatted_tax_id(self):
        v = self.tax_id
        if len(v) == 14:
            return f'{v[:2]}.{v[2:5]}.{v[5:8]}/{v[8:12]}-{v[12:]}'
        if len(v) == 11:
            return f'{v[:3]}.{v[3:6]}.{v[6:9]}-{v[9:]}'
        return v
    @property
    def whatsapp_digits(self):
        import re
        digits = re.sub(r'\D', '', self.whatsapp)
        if len(digits) in (10, 11):
            digits = '55' + digits
        return digits if len(digits) >= 10 else ''


class Contact(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='contacts')
    name = models.CharField('Nome', max_length=160)
    role = models.CharField('Cargo', max_length=120, blank=True)
    email = models.EmailField('E-mail', blank=True)
    phone = models.CharField('Telefone', max_length=30, blank=True)
    whatsapp = models.CharField('WhatsApp', max_length=30, blank=True)
    is_primary = models.BooleanField('Principal', default=False)
    notes = models.TextField('Observações', blank=True)
    class Meta:
        ordering = ['pk']


class CustomerStatus(models.Model):
    company = models.ForeignKey('core.Company', on_delete=models.CASCADE)
    name = models.CharField('Nome', max_length=80)
    color = models.CharField('Cor', max_length=7, default='#D3AF37')
    class Meta:
        ordering = ['name', 'pk']
        constraints = [models.UniqueConstraint(fields=['company', 'name'], name='customer_status_company_name')]
    def __str__(self):
        return self.name


class CustomerSegment(models.Model):
    company = models.ForeignKey('core.Company', on_delete=models.CASCADE)
    name = models.CharField('Nome', max_length=120)
    class Meta:
        ordering = ['name', 'pk']
        constraints = [models.UniqueConstraint(fields=['company', 'name'], name='customer_segment_company_name')]
    def __str__(self):
        return self.name
