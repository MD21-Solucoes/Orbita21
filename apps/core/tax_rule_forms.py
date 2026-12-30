import re
from decimal import Decimal
from django import forms
from django.db.models import Q
from django.utils import timezone
from .models import Product
from .tax_rule_models import TaxCalculationRule
from .tax_rule_engine import parse_formula, FormulaError, INPUTS

STATES = [(value, value) for value in 'AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO'.split()]
ALL_STATES = [('', 'Todas as UFs')] + STATES
GENERAL_FIELDS = ['name','tax','status','description','valid_from','valid_until']
APPLICATION_FIELDS = ['tax_regime','origin_state','destination_state','operation','recipient','cfops','application_scope','products','families','ncms','fiscal_code','classification']
CALCULATION_FIELDS = ['calculation_mode','calculation_type','rate','reduction','unit_amount','include_freight','include_insurance','include_other','subtract_discount','base_formula','amount_formula']


def codes(value, digits, label, single=False):
    if not value.strip(): return ''
    parts = re.split(r'[,;\n]+', value)
    result = []
    seen = set()
    for part in parts:
        code = re.sub(r'[.\s/-]', '', part)
        if not re.fullmatch(r'\d{'+str(digits)+'}', code):
            raise forms.ValidationError(f'Informe {label} com {digits} dígitos'+('.' if single else ', separados por vírgula.'))
        if code not in seen:
            result.append(code); seen.add(code)
    if single and len(result) != 1: raise forms.ValidationError('Informe apenas um código.')
    return ','.join(result)


def family_choices(company, existing=''):
    values = Product.objects.filter(company=company, is_active=True).exclude(category='').values_list('category',flat=True).order_by('category').distinct()
    names = {}
    for name in list(values) + (list(existing) if isinstance(existing,(list,tuple)) else [existing] if existing else []):
        name = name.strip()
        if name: names.setdefault(name.casefold(),name)
    return [('', 'Selecione uma família')] + [(name,name) for name in sorted(names.values(),key=str.casefold)]


class TaxRuleForm(forms.ModelForm):
    products = forms.ModelMultipleChoiceField(label='Produtos',queryset=Product.objects.none(),required=False,widget=forms.SelectMultiple(attrs={'class':'tax-target-select'}))
    families = forms.MultipleChoiceField(label='Famílias de produto',required=False,widget=forms.SelectMultiple(attrs={'class':'tax-target-select'}))
    revision = forms.IntegerField(widget=forms.HiddenInput, min_value=0)
    origin_state = forms.ChoiceField(label='UF de origem', choices=ALL_STATES, required=False)
    destination_state = forms.ChoiceField(label='UF de destino', choices=ALL_STATES, required=False)
    class Meta:
        model = TaxCalculationRule
        fields = GENERAL_FIELDS + APPLICATION_FIELDS + CALCULATION_FIELDS
        labels = {'product':'Produto'}
        widgets = {'description':forms.Textarea(attrs={'rows':3}), 'valid_from':forms.DateInput(format='%Y-%m-%d',attrs={'type':'date'}), 'valid_until':forms.DateInput(format='%Y-%m-%d',attrs={'type':'date'}), 'base_formula':forms.Textarea(attrs={'rows':3,'spellcheck':'false','placeholder':'VALOR_PRODUTOS + FRETE - DESCONTO'}), 'amount_formula':forms.Textarea(attrs={'rows':3,'spellcheck':'false','placeholder':'BASE_REDUZIDA * ALIQUOTA / 100'})}

    def __init__(self, *args, company, **kwargs):
        data = args[0] if args else kwargs.get('data')
        legacy_combined = False
        if data is not None:
            data = data.copy()
            def set_values(name, values):
                if hasattr(data,'setlist'): data.setlist(name,values)
                else: data[name] = values
            if 'products' not in data and data.get('product'): set_values('products',[data['product']])
            if 'families' not in data and data.get('product_family'): set_values('families',[data['product_family']])
            if 'application_scope' not in data:
                filled = [name for name in ['products','families','ncms'] if data.get(name)]
                scope = 'combined' if len(filled)>1 else {'products':'product','families':'family','ncms':'ncm'}.get(filled[0],'all') if filled else 'all'
                data['application_scope'] = scope
                legacy_combined = scope == 'combined'
            if args: args = (data,) + args[1:]
            else: kwargs['data'] = data
        super().__init__(*args, **kwargs)
        self.instance.company = company
        self.fields['tax'].required = True
        self.fields['tax_regime'].disabled = True
        self.initial['tax_regime'] = company.tax_regime
        ids = self.instance.product_ids or ([self.instance.product_id] if self.instance.product_id else [])
        families = self.instance.product_families or ([self.instance.product_family] if self.instance.product_family else [])
        self.initial['products'] = ids
        self.initial['families'] = families
        self.fields['products'].queryset = Product.objects.filter(company=company).filter(Q(is_active=True) | Q(pk__in=ids))
        self.fields['families'].choices = family_choices(company,families)[1:]
        self.fields['families'].help_text = 'Marque uma ou mais famílias dos produtos desta empresa.'
        if self.instance.application_scope != 'combined' and not legacy_combined:
            self.fields['application_scope'].choices = [(value,label) for value,label in self.fields['application_scope'].choices if value != 'combined']
        self.fields['revision'].initial = self.instance.version or 0
        if data is not None:
            keep = {'product':{'products'},'family':{'families'},'ncm':{'ncms'},'combined':{'products','families','ncms'}}.get(data.get('application_scope','all'),set())
            for name in {'products','families','ncms'} - keep:
                self.fields[name].disabled = True
                self.initial[name] = '' if name == 'ncms' else []
        for name in ['tax_regime','operation','recipient']:
            self.fields[name].choices = [('', 'Todos')] + list(self.fields[name].choices)[1:]
        self.fields['cfops'].help_text = 'Códigos completos, separados por vírgula. Em branco: todos.'
        self.fields['ncms'].help_text = 'Informe NCMs completos de 8 dígitos, com ou sem máscara, separados por vírgula.'
        self.fields['fiscal_code'].help_text = 'Informação cadastral; a validação fiscal será integrada ao emissor.'
        for name in ['rate','reduction','unit_amount']:
            self.fields[name].min_value = Decimal('0')
            self.fields[name].widget.attrs.update({'min':'0','step':'0.000001'})
        self.fields['reduction'].max_value = Decimal('100')
        self.fields['reduction'].widget.attrs['max'] = '100'

    def clean(self):
        data = super().clean()
        scope = data.get('application_scope')
        target = {'product':'products','family':'families','ncm':'ncms'}.get(scope)
        if target and not data.get(target) and target not in self.errors:
            self.add_error(target,'Selecione pelo menos um produto.' if target == 'products' else 'Selecione pelo menos uma família.' if target == 'families' else 'Informe pelo menos um NCM.')
        products = list(data.get('products') or [])
        families = list(data.get('families') or [])
        self.instance.product_ids = [item.pk for item in products]
        self.instance.product_families = families
        self.instance.product = products[0] if products else None
        self.instance.product_family = families[0] if families else ''
        if data.get('valid_from') and data.get('valid_until') and data['valid_until'] < data['valid_from']:
            self.add_error('valid_until','A data final deve ser igual ou posterior à inicial.')
        for name in ['rate','reduction','unit_amount']:
            value = data.get(name)
            if value is not None and (value < 0 or (name == 'reduction' and value > 100)):
                self.add_error(name,'Use um valor de 0 a 100.' if name == 'reduction' else 'Use um valor maior ou igual a zero.')
        if data.get('calculation_mode') == 'advanced':
            for name, allowed in [('base_formula',INPUTS),('amount_formula',INPUTS | {'BASE','BASE_REDUZIDA'})]:
                expression = data.get(name, '').strip()
                try: parse_formula(expression, allowed)
                except FormulaError as error: self.add_error(name, str(error))
        for name, max_length in [('fiscal_code',3),('classification',6)]:
            value = data.get(name,'')
            if value and not re.fullmatch(r'\d{2,3}' if name == 'fiscal_code' else r'\d{6}',value):
                self.add_error(name,'Informe 2 ou 3 dígitos, ou deixe em branco.' if name == 'fiscal_code' else 'Informe 6 dígitos ou deixe em branco.')
        return data

    def clean_cfops(self): return codes(self.cleaned_data['cfops'], 4, 'CFOPs')
    def clean_ncms(self): return codes(self.cleaned_data['ncms'], 8, 'NCMs')


class SimulationForm(forms.Form):
    VALOR_PRODUTOS = forms.DecimalField(label='Valor dos produtos (R$)', max_digits=16, decimal_places=4, min_value=0, initial=1000)
    FRETE = forms.DecimalField(label='Frete (R$)', max_digits=16, decimal_places=4, min_value=0, initial=0)
    SEGURO = forms.DecimalField(label='Seguro (R$)', max_digits=16, decimal_places=4, min_value=0, initial=0)
    OUTRAS_DESPESAS = forms.DecimalField(label='Outras despesas (R$)', max_digits=16, decimal_places=4, min_value=0, initial=0)
    DESCONTO = forms.DecimalField(label='Desconto (R$)', max_digits=16, decimal_places=4, min_value=0, initial=0)
    QUANTIDADE = forms.DecimalField(label='Quantidade', max_digits=16, decimal_places=4, min_value=Decimal('0.0001'), initial=1)
    ICMS_PROPRIO = forms.DecimalField(label='ICMS próprio a deduzir (R$)',max_digits=16,decimal_places=4,min_value=0,required=False,initial=0)
    operation_date = forms.DateField(label='Data da operação', initial=timezone.localdate, widget=forms.DateInput(format='%Y-%m-%d',attrs={'type':'date'}))
    tax_regime = forms.ChoiceField(label='Regime tributário da operação', choices=[('','Não informado')]+TaxCalculationRule.REGIMES, required=False)
    origin_state = forms.ChoiceField(label='UF de origem da operação', choices=[('','Não informada')]+STATES, required=False)
    destination_state = forms.ChoiceField(label='UF de destino da operação', choices=[('','Não informada')]+STATES, required=False)
    operation = forms.ChoiceField(label='Tipo de operação', choices=[('','Não informado')]+TaxCalculationRule.OPERATIONS, required=False)
    recipient = forms.ChoiceField(label='Perfil do destinatário', choices=[('','Não informado')]+TaxCalculationRule.RECIPIENTS, required=False)
    cfop = forms.CharField(label='CFOP da operação', max_length=4, required=False)
    ncm = forms.CharField(label='NCM da operação', max_length=10, required=False)
    product_family = forms.ChoiceField(label='Família da operação', required=False)
    product = forms.ModelChoiceField(label='Produto da operação', queryset=Product.objects.none(), required=False, empty_label='Não informado')

    def __init__(self, *args, company, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['tax_regime'].disabled = True
        self.initial['tax_regime'] = company.tax_regime
        self.fields['product'].queryset = Product.objects.filter(company=company, is_active=True)
        self.fields['product_family'].choices = family_choices(company)
        self.fields['product'].help_text = 'Ao selecionar um produto, a simulação utiliza a família e o NCM do cadastro dele.'

    def clean(self):
        data = super().clean()
        product = data.get('product')
        if product:
            data['product_family'] = product.category.strip()
            data['ncm'] = re.sub(r'\D','',product.ncm or '')
        return data

    def clean_cfop(self): return codes(self.cleaned_data['cfop'],4,'CFOP',single=True)
    def clean_ncm(self): return codes(self.cleaned_data['ncm'],8,'NCM',single=True)
