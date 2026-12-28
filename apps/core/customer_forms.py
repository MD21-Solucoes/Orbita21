import re
from django import forms
from django.forms import inlineformset_factory, BaseInlineFormSet
from .models import Customer, Contact, CustomerGroup, CustomerTag, Salesperson, CustomerStatus, CustomerSegment


class CustomerForm(forms.ModelForm):
    tax_contributor = forms.ChoiceField(label='Contribuinte do ICMS',choices=Customer._meta.get_field('tax_contributor').choices,required=False,widget=forms.RadioSelect)
    status = forms.ChoiceField(label="Status")
    salesperson = forms.CharField(label='Vendedor responsável', max_length=150, required=False, widget=forms.TextInput(attrs={'list': 'salesperson-options'}))
    group = forms.CharField(label='Grupo', max_length=120, required=False, widget=forms.TextInput(attrs={'list': 'group-options'}))
    tags = forms.CharField(label='Tags', max_length=1000, required=False, help_text='Separe as tags por vírgula.')
    class Meta:
        model = Customer
        exclude = ['company', 'owner', 'sync_id', 'created_at', 'updated_at', 'latitude', 'longitude', 'instagram', 'linkedin', 'lead_source']
        widgets = {'notes': forms.Textarea(attrs={'rows': 4}), 'segment': forms.TextInput(attrs={'list': 'segment-options'}), 'fiscal_notes':forms.Textarea(attrs={'rows':4})}
    def __init__(self, *args, company, **kwargs):
        super().__init__(*args, **kwargs)
        fiscal = ['state_registration','municipal_registration','suframa_registration','tax_contributor','fiscal_notes','fiscal_notes_on_invoice']
        if self.is_bound and not self.data.get('fiscal_data_present') and not any(name in self.data for name in fiscal):
            self.data = self.data.copy()
            for name in fiscal: self.data[name] = getattr(self.instance,name)
        self.fields['fiscal_notes'].help_text = 'Texto destinado às informações complementares da nota fiscal.'
        names = list(CustomerStatus.objects.filter(company=company).values_list('name', flat=True))
        if not names:
            names = ['Lead', 'Ativo', 'Inativo']
        if self.instance.pk and self.instance.status not in names:
            names.append(self.instance.status)
        self.fields['status'].choices = [(name, name) for name in names]
        self.company = company
        self.instance.company = company
        if self.instance.pk:
            self.initial['salesperson'] = str(self.instance.salesperson or '')
            self.initial['group'] = str(self.instance.group or '')
            self.initial['tags'] = ', '.join(self.instance.tags.values_list('name', flat=True))
        self.fields['tax_id'].widget.attrs['placeholder'] = 'CPF ou CNPJ'
    def clean(self):
        data = super().clean()
        data['state_registration'] = (data.get('state_registration') or '').strip()
        if not data['state_registration']:
            data['tax_contributor'] = 'non_contributor'
        elif not data.get('tax_contributor'):
            data['tax_contributor'] = 'non_contributor'
        return data
    def clean_tax_id(self):
        value = re.sub(r'[\s./-]', '', self.cleaned_data['tax_id']).upper()
        if value and not (re.fullmatch(r'\d{11}', value) or re.fullmatch(r'[A-Z0-9]{12}\d{2}', value)):
            raise forms.ValidationError('Informe um CPF com 11 dígitos ou CNPJ com 14 caracteres.')
        if value and Customer.objects.filter(company=self.company, tax_id=value).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('Já existe um cliente com este CNPJ/CPF nesta empresa.')
        return value
    def clean_tags(self):
        value = self.cleaned_data['tags']
        tags = list(dict.fromkeys(t.strip() for t in value.split(',') if t.strip()))
        if len(tags) > 30 or any(len(t) > 80 for t in tags):
            raise forms.ValidationError('Use até 30 tags, com no máximo 80 caracteres cada.')
        return tags
    def _post_clean(self):
        # Estes campos são editados por nome; a relação é resolvida por empresa ao salvar.
        values = {key: self.cleaned_data.pop(key, None) for key in ['salesperson', 'group', 'tags']}
        super()._post_clean()
        self.cleaned_data.update(values)
    def save(self, commit=True):
        customer = super().save(commit=False)
        for field, model in [('salesperson', Salesperson), ('group', CustomerGroup)]:
            value = self.cleaned_data.get(field)
            setattr(customer, field, model.objects.get_or_create(company=self.company, name=value)[0] if value else None)
        if commit:
            if customer.segment:
                CustomerSegment.objects.get_or_create(company=self.company,name=customer.segment)
            customer.save()
            customer.tags.set([CustomerTag.objects.get_or_create(company=self.company, name=name)[0] for name in self.cleaned_data.get('tags', [])])
        return customer


class ContactForm(forms.ModelForm):
    class Meta:
        model = Contact
        fields = ['name', 'role', 'email', 'phone', 'whatsapp', 'notes', 'is_primary']
        widgets = {'notes': forms.Textarea(attrs={'rows': 2})}


class ContactFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()
        primary = 0
        for form in self.forms:
            data = getattr(form, 'cleaned_data', {})
            item = data.get('id')
            if item and not self.get_queryset().filter(pk=item.pk).exists():
                raise forms.ValidationError('Contato inválido para este cliente.')
            if data and not data.get('DELETE') and data.get('name') and data.get('is_primary'):
                primary += 1
        if primary > 1:
            raise forms.ValidationError('Escolha apenas um contato principal.')


Contacts = inlineformset_factory(Customer, Contact, form=ContactForm, formset=ContactFormSet, extra=1, can_delete=True, max_num=100, validate_max=True)
