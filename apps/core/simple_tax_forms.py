from copy import deepcopy
from decimal import Decimal
from django import forms
from django.forms.models import fields_for_model
from .tax_rule_models import TaxCalculationRule
from .tax_rule_forms import TaxRuleForm, CALCULATION_FIELDS, codes
from .tax_rule_engine import INPUTS, parse_formula, FormulaError

CARDS = [
 ('cfop','CFOP e Situação Tributária (CSOSN)','CFOPs e enquadramento da operação'),
 ('ipi','IPI','Situação tributária, enquadramento e cálculo'),
 ('difal','ICMS interestadual (DIFAL)','Alíquotas interna e interestadual'),
 ('fcp','Fundo de Combate à Pobreza (FCP)','Base de cálculo e percentual'),
 ('icms','ICMS (Simples Nacional)','Cálculo e informação de crédito'),
 ('icms_st','ICMS-ST (Substituição Tributária)','MVA e parâmetros da substituição'),
 ('ibpt','Tabela do IBPT','Parâmetros manuais de tributos aproximados'),
 ('adjustments','Lançamentos de ajuste de ICMS','Código, valor e informações do ajuste'),
 ('pis','PIS','Situação tributária e cálculo'),
 ('cofins','COFINS','Situação tributária e cálculo'),
 ('reform','IBS e CBS (Reforma Tributária)','Reservado para a próxima etapa'),
]
CARD_INFO = {key:(title,subtitle) for key,title,subtitle in CARDS}
STATE_COMPONENTS = {'cfop','difal','fcp','icms','icms_st'}
STATE_CHOICES = [('AC','Acre'),('AL','Alagoas'),('AP','Amapá'),('AM','Amazonas'),('BA','Bahia'),('CE','Ceará'),('DF','Distrito Federal'),('ES','Espírito Santo'),('GO','Goiás'),('MA','Maranhão'),('MT','Mato Grosso'),('MS','Mato Grosso do Sul'),('MG','Minas Gerais'),('PA','Pará'),('PB','Paraíba'),('PR','Paraná'),('PE','Pernambuco'),('PI','Piauí'),('RJ','Rio de Janeiro'),('RN','Rio Grande do Norte'),('RS','Rio Grande do Sul'),('RO','Rondônia'),('RR','Roraima'),('SC','Santa Catarina'),('SP','São Paulo'),('SE','Sergipe'),('TO','Tocantins')]
CSOSN = [(value,value) for value in ['101','102','103','201','202','203','300','400','500','900']]
PARAM_FIELDS = {
 'cfop':['cfops','csosn','notes'],
 'ipi':['cst','enquadramento','notes'],
 'difal':['internal_rate','interstate_rate','notes'],
 'fcp':['notes'],
 'icms':['credit_rate','notes'],
 'icms_st':['mva','notes'],
 'ibpt':['federal_rate','state_rate','municipal_rate','source_reference','notes'],
 'adjustments':['adjustment_code','adjustment_value','notes'],
 'pis':['cst','notes'],'cofins':['cst','notes'],
}

class RuleSetupForm(TaxRuleForm):
    def __init__(self,*args,company,**kwargs):
        super().__init__(*args,company=company,**kwargs)
        self.fields['tax'].required=False
        visible={'name','status','valid_from','valid_until','description','application_scope','products','families','ncms','revision'}
        for name in set(self.fields)-visible:
            self.fields[name].disabled=True
        self.initial['tax_regime']=company.tax_regime
        allowed={'product','family','ncm'}
        if self.instance.pk:allowed.add(self.instance.application_scope)
        self.fields['application_scope'].choices=[('','Selecione o alcance da regra')]+[(value,label) for value,label in TaxCalculationRule._meta.get_field('application_scope').choices if value in allowed]
        if not self.instance.pk and not self.is_bound:self.initial['application_scope']=''

class TaxComponentForm(forms.Form):
    revision=forms.IntegerField(min_value=0,widget=forms.HiddenInput)
    enabled=forms.BooleanField(label='Ativar estes parâmetros na regra',required=False,initial=True)
    def __init__(self,*args,kind,**kwargs):
        super().__init__(*args,**kwargs)
        self.kind=kind
        if kind in STATE_COMPONENTS:
            self.fields['state_scope']=forms.ChoiceField(label='Aplicar nos estados de destino',choices=[('all','Todos os estados e Distrito Federal'),('selected','Somente os estados selecionados')],initial='all',required=False,widget=forms.RadioSelect)
            self.fields['destination_states']=forms.MultipleChoiceField(label='Estados de destino',choices=[(uf,f'{uf} — {name}') for uf,name in STATE_CHOICES],required=False,widget=forms.CheckboxSelectMultiple)
        if kind not in {'cfop','adjustments'}:
            fields=fields_for_model(TaxCalculationRule,fields=CALCULATION_FIELDS)
            for name,field in fields.items():
                self.fields[name]=deepcopy(field)
                if name in {'rate','reduction','unit_amount'}:
                    self.fields[name].required=False
                    self.fields[name].widget.attrs.update(min='0',step='0.000001')
            for name in ['base_formula','amount_formula']:
                self.fields[name].widget=forms.Textarea(attrs={'rows':3,'spellcheck':'false'})
            if kind in {'difal','icms_st','ibpt'}:
                self.fields['calculation_type'].choices=[('percentage','Percentual')]
        extra={
          'cfops':forms.CharField(label='CFOPs',max_length=400,required=False,help_text='Códigos com 4 dígitos, separados por vírgula.'),
          'csosn':forms.ChoiceField(label='CSOSN',choices=[('','Selecione')]+CSOSN,required=False),
          'cst':forms.RegexField(label='CST',regex=r'^\d{2}$',max_length=2,required=False,help_text='Informe o código com 2 dígitos.'),
          'enquadramento':forms.RegexField(label='Código de enquadramento do IPI',regex=r'^\d{3}$',max_length=3,required=False),
          'source_reference':forms.CharField(label='Referência / versão da fonte IBPT',max_length=180,required=False),
          'adjustment_code':forms.CharField(label='Código do ajuste de ICMS',max_length=20,required=False),
          'notes':forms.CharField(label='Observações dos parâmetros',max_length=4000,required=False,widget=forms.Textarea(attrs={'rows':3})),
        }
        labels={'credit_rate':'Percentual de crédito do ICMS (%)','mva':'MVA (%)','internal_rate':'Alíquota interna (%)','interstate_rate':'Alíquota interestadual (%)','federal_rate':'Tributos federais aproximados (%)','state_rate':'Tributos estaduais aproximados (%)','municipal_rate':'Tributos municipais aproximados (%)','adjustment_value':'Valor do ajuste (R$)'}
        for name in PARAM_FIELDS[kind]:
            self.fields[name]=extra[name] if name in extra else forms.DecimalField(label=labels[name],max_digits=16,decimal_places=6,required=False,initial=0)
        for name in ['calculation_mode','calculation_type']:
            if name in self.fields:self.fields[name].initial='guided' if name=='calculation_mode' else 'percentage'
        for name in ['rate','reduction','unit_amount']:
            if name in self.fields:self.fields[name].initial=0
        for name in ['include_freight','include_insurance','include_other','subtract_discount']:
            if name in self.fields:self.fields[name].initial=True

    def clean(self):
        data=super().clean()
        if self.kind in STATE_COMPONENTS:
            data['state_scope']=data.get('state_scope') or 'all'
            if data['state_scope']=='selected':
                data['destination_states']=list(dict.fromkeys(data.get('destination_states') or []))
                if not data['destination_states']:self.add_error('destination_states','Selecione pelo menos um estado ou escolha todos os estados.')
            else:data['destination_states']=[]
        if 'cfops' in data:data['cfops']=codes(data['cfops'],4,'CFOPs')
        for name,field in self.fields.items():
            if isinstance(field,forms.DecimalField):
                value=data.get(name) or Decimal('0')
                data[name]=value
                if name!='adjustment_value' and value<0:self.add_error(name,'Informe um valor maior ou igual a zero.')
                if name=='reduction' and value>100:self.add_error(name,'A redução não pode ultrapassar 100%.')
        if data.get('calculation_mode')=='advanced':
            for name,allowed in [('base_formula',INPUTS),('amount_formula',INPUTS|{'BASE','BASE_REDUZIDA'})]:
                try:parse_formula(data.get(name,''),allowed)
                except FormulaError as error:self.add_error(name,str(error))
        if self.kind=='difal' and data.get('calculation_mode')=='guided' and data.get('internal_rate',0)<data.get('interstate_rate',0):
            self.add_error('internal_rate','A alíquota interna deve ser maior ou igual à interestadual neste modelo.')
        return data
