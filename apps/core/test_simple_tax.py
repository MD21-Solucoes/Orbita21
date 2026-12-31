from decimal import Decimal
from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.urls import reverse
from .models import Company, Product
from .tax_rule_models import TaxCalculationRule
from .simple_tax_forms import CARDS
from .simple_tax_views import component_result

class SimpleTaxWorkflowTests(TestCase):
    def setUp(self):
        self.user=get_user_model().objects.create_user(username='simple-tax',password='test-only')
        self.company=Company.objects.create(name='Empresa Simples',tax_regime='simples')
        self.other=Company.objects.create(name='Outra',tax_regime='simples')
        self.client.force_login(self.user)
        session=self.client.session;session['company_id']=self.company.pk;session.save()
        self.data={'name':'Regra para mercadorias','status':'draft','description':'Exemplo','valid_from':'2026-01-01','valid_until':'2027-12-31','application_scope':'ncm','ncms':'1234.56.78','revision':'0'}
        self.params={'action':'save','revision':'1','enabled':'on','calculation_mode':'guided','calculation_type':'percentage','rate':'10','reduction':'0','unit_amount':'0','include_freight':'on','include_insurance':'on','include_other':'on','subtract_discount':'on','credit_rate':'2'}
        self.scenario={'sim-VALOR_PRODUTOS':'1000','sim-FRETE':'0','sim-SEGURO':'0','sim-OUTRAS_DESPESAS':'0','sim-DESCONTO':'0','sim-QUANTIDADE':'1','sim-operation_date':'2026-02-01','sim-ncm':'12345678'}

    def create(self):
        response=self.client.post(reverse('simple_tax_rule_create'),self.data)
        self.assertEqual(response.status_code,302)
        rule=TaxCalculationRule.objects.get(company=self.company)
        self.assertRedirects(response,reverse('simple_tax_rule_overview',args=[rule.pk]))
        return rule

    def test_first_screen_contains_only_general_data_and_targets(self):
        response=self.client.get(reverse('simple_tax_rule_create'))
        for name in ['name','status','valid_from','valid_until','description','application_scope','products','families','ncms']:
            self.assertContains(response,f'name="{name}"')
        for name in ['tax','rate','tax_regime','calculation_mode']:
            self.assertNotContains(response,f'name="{name}"')
        self.assertEqual(reverse('simple_tax_rule_create'),'/impostos/nova/')
        self.assertContains(self.client.get(reverse('tax_rule_list')),reverse('simple_tax_rule_create'))

    def test_target_required_and_regime_is_taken_from_company(self):
        invalid=dict(self.data,application_scope='all',tax_regime='real')
        response=self.client.post(reverse('simple_tax_rule_create'),invalid)
        self.assertIn('application_scope',response.context['form'].errors)
        rule=self.create()
        self.assertEqual((rule.tax_regime,rule.tax,rule.ncms,rule.tax_configurations),('simples','','12345678',{}))

    def test_rule_tabs_keep_parameters_and_existing_calculations_accessible(self):
        rule=self.create()
        url=reverse('simple_tax_rule_overview',args=[rule.pk])
        parameters=self.client.get(url)
        self.assertEqual(parameters.context['tab'],'parameters')
        self.assertContains(parameters,'Parâmetros dos impostos')
        self.assertContains(parameters,'Cálculos dos impostos')
        for key,title,subtitle in CARDS:self.assertContains(parameters,title)
        calculations=self.client.get(url+'?tab=calculations')
        self.assertEqual(calculations.context['tab'],'calculations')
        self.assertEqual(len(calculations.context['calculation_cards']),8)
        self.assertContains(calculations,reverse('simple_tax_component',args=[rule.pk,'icms'])+'#calculo')
        self.assertNotContains(calculations,'CFOP e Situação Tributária (CSOSN)')
        component=self.client.get(reverse('simple_tax_component',args=[rule.pk,'icms']))
        self.assertContains(component,'id="calculo"')
        rule.refresh_from_db()
        self.assertEqual((rule.version,rule.tax_configurations),(1,{}))

    def test_cfop_picker_uses_shared_fiscal_registry_and_saves_multiple_codes(self):
        from .models import FiscalCode
        FiscalCode.objects.create(kind='cfop',code='5102',description='Venda de mercadoria')
        FiscalCode.objects.create(kind='cfop',code='6102',description='Venda interestadual')
        rule=self.create()
        url=reverse('simple_tax_component',args=[rule.pk,'cfop'])
        page=self.client.get(url)
        self.assertContains(page,'data-fiscal-picker="cfop"')
        self.assertContains(page,'data-target="id_cfops" data-multiple="true"')
        self.assertContains(page,reverse('settings_fiscal_lookup',args=['cfop']))
        self.assertContains(page,reverse('settings_fiscal_codes',args=['cfop']))
        lookup=self.client.get(reverse('settings_fiscal_lookup',args=['cfop']),{'q':'Venda'})
        self.assertEqual({item['value'] for item in lookup.json()['results']},{'5102','6102'})
        response=self.client.post(url,{'action':'save','revision':'1','enabled':'on','cfops':'5102, 6102','csosn':'102'})
        self.assertEqual(response.status_code,302)
        rule.refresh_from_db()
        self.assertEqual(rule.tax_configurations['cfop']['cfops'],'5102,6102')
        self.assertEqual(rule.cfops,'5102,6102')

    def test_state_selection_is_available_only_on_requested_components(self):
        from .simple_tax_forms import TaxComponentForm, STATE_COMPONENTS
        rule=self.create()
        for kind in STATE_COMPONENTS:
            page=self.client.get(reverse('simple_tax_component',args=[rule.pk,kind]))
            self.assertContains(page,'Estados de destino')
            self.assertEqual(len(page.context['form'].fields['destination_states'].choices),27)
            self.assertContains(page,'DF — Distrito Federal')
            self.assertEqual(page.context['form']['state_scope'].value(),'all')
        self.assertNotIn('destination_states',TaxComponentForm(kind='ipi').fields)
        self.assertNotIn('destination_states',TaxComponentForm(kind='pis').fields)

    def test_states_validate_and_persist_independently_with_history(self):
        rule=self.create();url=reverse('simple_tax_component',args=[rule.pk,'icms'])
        invalid=self.client.post(url,dict(self.params,state_scope='selected'))
        self.assertIn('destination_states',invalid.context['form'].errors)
        invalid=self.client.post(url,dict(self.params,state_scope='selected',destination_states=['ZZ']))
        self.assertIn('destination_states',invalid.context['form'].errors)
        response=self.client.post(url,dict(self.params,state_scope='selected',destination_states=['SP','RJ','DF']))
        self.assertEqual(response.status_code,302)
        rule.refresh_from_db()
        self.assertEqual(rule.tax_configurations['icms']['destination_states'],['SP','RJ','DF'])
        self.assertEqual(rule.revisions.get(version=2).snapshot['tax_configurations']['icms']['destination_states'],['SP','RJ','DF'])
        cfop=reverse('simple_tax_component',args=[rule.pk,'cfop'])
        self.client.post(cfop,{'action':'save','revision':'2','enabled':'on','cfops':'5102','csosn':'102','state_scope':'selected','destination_states':['MG']})
        rule.refresh_from_db()
        self.assertEqual(rule.tax_configurations['cfop']['destination_states'],['MG'])
        self.assertEqual(rule.tax_configurations['icms']['destination_states'],['SP','RJ','DF'])
        reopened=self.client.get(url)
        self.assertEqual(reopened.context['form']['destination_states'].value(),['SP','RJ','DF'])
        self.client.post(url,dict(self.params,revision='3',state_scope='all',destination_states=['SP']))
        rule.refresh_from_db()
        self.assertEqual(rule.tax_configurations['icms']['destination_states'],[])
        self.assertEqual(rule.tax_configurations['cfop']['destination_states'],['MG'])

    def test_state_applicability_matches_destination_and_legacy_remains_unrestricted(self):
        from datetime import date
        from .simple_tax_views import component_applicability
        rule=TaxCalculationRule()
        scenario={'operation_date':date(2026,1,1),'origin_state':'SP','destination_state':'RJ'}
        params={'state_scope':'selected','destination_states':['SP','DF']}
        for kind in ['cfop','difal','fcp','icms','icms_st']:
            self.assertEqual(component_applicability(rule,kind,params,scenario)['outcome'],'mismatch')
            self.assertEqual(component_applicability(rule,kind,params,dict(scenario,destination_state='DF'))['outcome'],'ok')
            self.assertEqual(component_applicability(rule,kind,params,dict(scenario,destination_state=''))['outcome'],'missing')
            self.assertEqual(component_applicability(rule,kind,{},scenario)['outcome'],'ok')
        result=component_result(rule,'cfop',dict(params,cfops='5102',csosn='102'),scenario)
        self.assertEqual(result['applicability']['outcome'],'mismatch')
        own=self.create()
        response=self.client.post(reverse('simple_tax_component',args=[own.pk,'icms']),dict(self.params,**self.scenario,action='simulate',state_scope='selected',destination_states=['SP'],**{'sim-destination_state':'RJ'}))
        self.assertEqual(response.context['result']['applicability']['outcome'],'mismatch')
        self.assertContains(response,'Estados de destino deste tributo')
        own.refresh_from_db();self.assertEqual(own.tax_configurations,{})

    def test_cards_are_independent_and_include_reserved_reform(self):
        rule=self.create()
        response=self.client.get(reverse('simple_tax_rule_overview',args=[rule.pk]))
        for key,title,subtitle in CARDS:self.assertContains(response,title)
        url=reverse('simple_tax_component',args=[rule.pk,'cfop'])
        self.assertEqual(self.client.post(url,{'action':'save','revision':'1','enabled':'on','cfops':'5102,6102','csosn':'102'}).status_code,302)
        rule.refresh_from_db()
        self.assertEqual((rule.version,rule.cfops,rule.fiscal_code),(2,'5102,6102','102'))
        url=reverse('simple_tax_component',args=[rule.pk,'icms'])
        self.assertEqual(self.client.post(url,dict(self.params,revision='2')).status_code,302)
        rule.refresh_from_db()
        self.assertEqual(set(rule.tax_configurations),{'cfop','icms'})
        self.assertEqual(rule.revisions.count(),3)
        self.assertEqual(rule.revisions.get(version=1).snapshot['tax_configurations'],{})
        reserved=reverse('simple_tax_component',args=[rule.pk,'reform'])
        self.assertContains(self.client.get(reserved),'Reservado para a próxima etapa')
        self.assertEqual(self.client.post(reserved,{'action':'save'}).status_code,403)

    def test_component_simulation_does_not_save_and_reports_credit(self):
        rule=self.create()
        url=reverse('simple_tax_component',args=[rule.pk,'icms'])
        response=self.client.post(url,dict(self.params,**self.scenario,action='simulate'))
        self.assertEqual(response.context['result']['amount'],Decimal('100.00'))
        self.assertEqual(response.context['result']['credit'],Decimal('20.00'))
        rule.refresh_from_db();self.assertEqual((rule.version,rule.tax_configurations),(1,{}))

    def test_component_conflict_and_formula_validation(self):
        rule=self.create();url=reverse('simple_tax_component',args=[rule.pk,'icms'])
        response=self.client.post(url,dict(self.params,revision='0'))
        self.assertEqual(response.status_code,409)
        response=self.client.post(url,dict(self.params,calculation_mode='advanced',base_formula='__import__("os")',amount_formula='BASE'))
        self.assertIn('base_formula',response.context['form'].errors)
        rule.refresh_from_db();self.assertEqual(rule.tax_configurations,{})

    def test_regime_filters_and_unsupported_regimes_block_configuration(self):
        own=self.create()
        hidden=TaxCalculationRule.objects.create(company=self.company,tax_regime='presumido',name='Regra lucro presumido',tax='ipi')
        page=self.client.get(reverse('tax_rule_list'))
        self.assertContains(page,own.name);self.assertNotContains(page,hidden.name)
        for regime in ['','presumido','real','mei']:
            self.company.tax_regime=regime;self.company.save(update_fields=['tax_regime'])
            self.assertEqual(self.client.get(reverse('simple_tax_rule_create')).status_code,403)
            self.assertEqual(self.client.post(reverse('simple_tax_rule_create'),self.data).status_code,403)
        self.assertEqual(TaxCalculationRule.objects.count(),2)

    def test_company_scope_csrf_and_duplicates_keep_configs(self):
        rule=self.create()
        foreign=TaxCalculationRule.objects.create(company=self.other,tax_regime='simples',name='Alheia')
        self.assertEqual(self.client.get(reverse('simple_tax_rule_overview',args=[foreign.pk])).status_code,404)
        self.assertEqual(self.client.post(reverse('simple_tax_component',args=[foreign.pk,'icms']),self.params).status_code,404)
        self.client.post(reverse('simple_tax_component',args=[rule.pk,'icms']),self.params)
        self.client.post(reverse('tax_rule_duplicate',args=[rule.pk]))
        rule.refresh_from_db();copy=TaxCalculationRule.objects.get(name=rule.name+' (cópia)')
        self.assertEqual(copy.tax_configurations,rule.tax_configurations)
        client=Client(enforce_csrf_checks=True);client.force_login(self.user)
        session=client.session;session['company_id']=self.company.pk;session.save()
        self.assertEqual(client.post(reverse('simple_tax_rule_create'),self.data).status_code,403)

    def test_guided_component_arithmetic_and_manual_adjustments(self):
        rule=TaxCalculationRule(rate=Decimal('0'),reduction=Decimal('0'),unit_amount=Decimal('0'))
        base={'calculation_mode':'guided','calculation_type':'percentage','rate':Decimal('18'),'reduction':Decimal('0'),'unit_amount':Decimal('0'),'include_freight':True,'include_insurance':True,'include_other':True,'subtract_discount':True}
        scenario={'VALOR_PRODUTOS':Decimal('1000'),'QUANTIDADE':Decimal('1'),'operation_date':__import__('datetime').date(2026,1,1),'ICMS_PROPRIO':Decimal('100')}
        result=component_result(rule,'icms_st',dict(base,mva=Decimal('40')),scenario)
        self.assertEqual((result['base'],result['amount']),(Decimal('1400.00'),Decimal('152.00')))
        result=component_result(rule,'difal',dict(base,internal_rate=Decimal('18'),interstate_rate=Decimal('12')),scenario)
        self.assertEqual(result['amount'],Decimal('60.00'))
        result=component_result(rule,'ibpt',dict(base,federal_rate=Decimal('5'),state_rate=Decimal('4'),municipal_rate=Decimal('1')),scenario)
        self.assertEqual(result['amount'],Decimal('100.00'))
        self.assertEqual(component_result(rule,'adjustments',{'adjustment_value':Decimal('-10')},scenario)['amount'],Decimal('-10'))
