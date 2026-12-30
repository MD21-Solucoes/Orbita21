from datetime import date
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase, SimpleTestCase, Client
from django.urls import reverse
from .models import Company, Product
from .tax_rule_models import TaxCalculationRule, TaxRuleRevision
from .tax_rule_engine import simulate, applicability, parse_formula, evaluate_formula, INPUTS, FormulaError
from .tax_rule_forms import TaxRuleForm


class TaxArithmeticTests(SimpleTestCase):
    def rule(self, **kwargs):
        defaults = dict(rate=Decimal('18'), reduction=Decimal('10'), unit_amount=Decimal('2.5'))
        defaults.update(kwargs)
        return TaxCalculationRule(**defaults)

    def test_guided_percentage_and_decimal_rounding(self):
        result = simulate(self.rule(), {'VALOR_PRODUTOS':Decimal('1000'),'FRETE':Decimal('100')})
        self.assertEqual((result['base'],result['reduced'],result['amount']), (Decimal('1100.00'),Decimal('990.00'),Decimal('178.20')))
        result = simulate(self.rule(reduction=Decimal('0')), {'VALOR_PRODUTOS':Decimal('0.025')})
        self.assertEqual((result['base'],result['amount']), (Decimal('0.03'),Decimal('0.01')))

    def test_unit_and_advanced_modes(self):
        result = simulate(self.rule(calculation_type='unit'), {'VALOR_PRODUTOS':Decimal('100'),'QUANTIDADE':Decimal('3')})
        self.assertEqual(result['amount'],Decimal('7.50'))
        rule = self.rule(calculation_mode='advanced',base_formula='VALOR_PRODUTOS - DESCONTO',amount_formula='(BASE_REDUZIDA * ALIQUOTA) / 100 + 0.1 + 0.2')
        result = simulate(rule, {'VALOR_PRODUTOS':Decimal('100'),'DESCONTO':Decimal('10')})
        self.assertEqual(result['amount'],Decimal('14.88'))
        self.assertEqual(evaluate_formula('0.1 + 0.2',{},INPUTS),Decimal('0.3'))

    def test_rejects_non_arithmetic_and_resource_exhaustion(self):
        for expression in ['__import__("os")','VALOR_PRODUTOS.__class__','[1][0]','2 ** 9','1e99','True','BASE + 1','x + 1', '1' + '+1'*100, '(' * 300 + '1' + ')' * 300]:
            with self.subTest(expression=expression[:40]), self.assertRaises(FormulaError):
                parse_formula(expression,INPUTS)
        for expression in ['1 / 0','1000000000000000 * 10']:
            with self.assertRaises(FormulaError): evaluate_formula(expression,{},INPUTS)
        with self.assertRaises(FormulaError): simulate(self.rule(), {'VALOR_PRODUTOS':Decimal('1'),'DESCONTO':Decimal('2')})

    def test_application_matching_missing_and_date(self):
        rule = self.rule(origin_state='SP',cfops='5102,6102',ncms='12345678',valid_from=date(2026,1,1))
        data = {'operation_date':date(2026,2,1),'origin_state':'SP','cfop':'5102','ncm':'12345678'}
        self.assertEqual(applicability(rule,data)['outcome'],'ok')
        data['origin_state']='RJ'
        self.assertEqual(applicability(rule,data)['outcome'],'mismatch')
        data['origin_state']=''
        self.assertEqual(applicability(rule,data)['outcome'],'missing')
        data['operation_date']=date(2025,1,1)
        self.assertEqual(applicability(rule,data)['outcome'],'mismatch')


class TaxRuleWorkflowTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name='Empresa regras',tax_regime='simples')
        self.other = Company.objects.create(name='Outra')
        self.user = get_user_model().objects.create_user(username='tax-rules',password='test-only')
        self.client.force_login(self.user)
        session = self.client.session; session['company_id']=self.company.pk; session.save()
        self.data = {'action':'save','revision':'0','name':'ICMS de exemplo','tax':'icms','status':'draft','description':'Regra ilustrativa','calculation_mode':'guided','calculation_type':'percentage','rate':'18','reduction':'10','unit_amount':'0','include_freight':'on','include_insurance':'on','include_other':'on','subtract_discount':'on'}
        self.scenario = {'sim-'+key:value for key,value in {'VALOR_PRODUTOS':'1000','FRETE':'100','SEGURO':'0','OUTRAS_DESPESAS':'0','DESCONTO':'0','QUANTIDADE':'1','operation_date':'2026-02-01'}.items()}

    def create_rule(self):
        response = self.client.post(reverse('tax_rule_create'),self.data)
        self.assertEqual(response.status_code,302)
        return TaxCalculationRule.objects.get(company=self.company)

    def test_create_and_versioned_edit(self):
        rule = self.create_rule()
        self.assertEqual(rule.version,1)
        response = self.client.post(reverse('tax_rule_edit',args=[rule.pk]),dict(self.data,revision='1',rate='20'))
        self.assertEqual(response.status_code,302)
        rule.refresh_from_db()
        self.assertEqual((rule.version,rule.rate),(2,Decimal('20')))
        self.assertEqual(rule.revisions.count(),2)
        self.assertEqual(Decimal(rule.revisions.get(version=1).snapshot['rate']),Decimal('18'))
        self.assertEqual(rule.revisions.get(version=1).created_by,self.user)

    def test_simulation_never_saves_rule_changes(self):
        rule = self.create_rule()
        data = dict(self.data,**self.scenario,action='simulate',revision='1',rate='20')
        response = self.client.post(reverse('tax_rule_edit',args=[rule.pk]),data)
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.context['result']['amount'],Decimal('198.00'))
        self.assertContains(response,'Memória de cálculo')
        rule.refresh_from_db()
        self.assertEqual((rule.rate,rule.version),(Decimal('18'),1))
        self.assertEqual(rule.revisions.count(),1)
        data['revision']='0'
        response = self.client.post(reverse('tax_rule_create'),data)
        self.assertIsNotNone(response.context['result'])
        self.assertEqual(TaxCalculationRule.objects.count(),1)

    def test_simulation_reports_division_error(self):
        data = dict(self.data,**self.scenario,action='simulate',calculation_mode='advanced',base_formula='VALOR_PRODUTOS',amount_formula='BASE / 0')
        response = self.client.post(reverse('tax_rule_create'),data)
        self.assertIsNone(response.context['result'])
        self.assertContains(response,'dividir por zero')
        self.assertFalse(TaxCalculationRule.objects.exists())

    def test_validation_selects_correct_tab(self):
        response = self.client.post(reverse('tax_rule_create'),dict(self.data,valid_from='2026-02-02',valid_until='2026-01-01'))
        self.assertEqual(response.context['tab'],'general')
        response = self.client.post(reverse('tax_rule_create'),dict(self.data,calculation_mode='advanced',base_formula='1',amount_formula='evil()'))
        self.assertEqual(response.context['tab'],'calculation')
        self.assertIn('amount_formula',response.context['form'].errors)
        for changes in [{'reduction':'101'},{'rate':'-1'},{'cfops':'abc'},{'ncms':'123'},{'origin_state':'XX'}]:
            response = self.client.post(reverse('tax_rule_create'),dict(self.data,**changes))
            self.assertTrue(response.context['form'].errors)
        self.assertFalse(TaxCalculationRule.objects.exists())

    def test_codes_are_normalized_and_other_company_product_rejected(self):
        product = Product.objects.create(company=self.other,name='Outro produto')
        data = dict(self.data,ncms='1234.56.78, 12345678',cfops='5102;6102',fiscal_code='00')
        form = TaxRuleForm(data,company=self.company)
        self.assertTrue(form.is_valid(),form.errors)
        self.assertEqual(form.cleaned_data['ncms'],'12345678')
        self.assertEqual(form.cleaned_data['cfops'],'5102,6102')
        form = TaxRuleForm(dict(data,product=str(product.pk)),company=self.company)
        self.assertIn('products',form.errors)

    def test_optimistic_conflict_preserves_existing_revision(self):
        rule = self.create_rule()
        response = self.client.post(reverse('tax_rule_edit',args=[rule.pk]),dict(self.data,revision='0',rate='99'))
        self.assertEqual(response.status_code,409)
        rule.refresh_from_db()
        self.assertEqual((rule.rate,rule.version),(Decimal('18'),1))
        self.assertEqual(rule.revisions.count(),1)

    def test_duplicate_and_deactivate_preserve_history(self):
        rule = self.create_rule()
        rule.status='active';rule.save(update_fields=['status'])
        response = self.client.post(reverse('tax_rule_duplicate',args=[rule.pk]))
        self.assertEqual(response.status_code,302)
        copy = TaxCalculationRule.objects.exclude(pk=rule.pk).get()
        self.assertEqual((copy.company,copy.status,copy.version),(self.company,'draft',1))
        self.assertEqual(copy.revisions.count(),1)
        self.client.post(reverse('tax_rule_deactivate',args=[rule.pk]),{'revision':'0'})
        rule.refresh_from_db();self.assertEqual(rule.status,'active')
        self.client.post(reverse('tax_rule_deactivate',args=[rule.pk]),{'revision':'1'})
        rule.refresh_from_db();self.assertEqual((rule.status,rule.version),('inactive',2))
        self.assertEqual(rule.revisions.count(),2)

    def test_tenant_isolation_for_all_actions_and_lists(self):
        other = TaxCalculationRule.objects.create(company=self.other,name='SEGREDO OUTRA EMPRESA',tax='ipi',version=1)
        self.assertNotContains(self.client.get(reverse('tax_rule_list')),other.name)
        for name in ['tax_rule_edit','tax_rule_duplicate','tax_rule_deactivate']:
            url=reverse(name,args=[other.pk])
            response=self.client.get(url) if name=='tax_rule_edit' else self.client.post(url,self.data)
            self.assertEqual(response.status_code,404)
        other.refresh_from_db();self.assertEqual(other.version,1)

    def test_login_company_csrf_and_post_only_mutations(self):
        rule = self.create_rule()
        for name in ['tax_rule_duplicate','tax_rule_deactivate']:
            self.assertEqual(self.client.get(reverse(name,args=[rule.pk])).status_code,405)
        client=Client(enforce_csrf_checks=True);client.force_login(self.user)
        session=client.session;session['company_id']=self.company.pk;session.save()
        self.assertEqual(client.post(reverse('tax_rule_create'),self.data).status_code,403)
        self.client.logout()
        self.assertEqual(self.client.get(reverse('tax_rule_list')).status_code,302)
        self.client.force_login(self.user)
        self.assertRedirects(self.client.get(reverse('tax_rule_list')),reverse('companies'))

    def test_taxes_module_tabs_and_filters(self):
        self.assertNotContains(self.client.get(reverse('settings_home')),'Regras de cálculo de impostos')
        self.assertEqual(reverse('taxes_home'), reverse('tax_rule_list'))
        self.assertEqual(reverse('tax_rule_list'), '/impostos/')
        response = self.client.get(reverse('taxes_home'))
        self.assertContains(response, '<h1>Impostos</h1>', html=True)
        self.assertEqual(response.context['active'], 'impostos')
        response=self.client.get(reverse('tax_rule_create'))
        for tab in ['general','application','calculation','simulation']:
            self.assertContains(response,f'data-tax-tab="{tab}"')
        rule=self.create_rule()
        self.assertContains(self.client.get(reverse('tax_rule_list')+'?tax=icms&status=draft'),rule.name)
        self.assertNotContains(self.client.get(reverse('tax_rule_list')+'?tax=ipi'),rule.name)

    def test_simulation_conditions_do_not_overwrite_rule_conditions(self):
        data = dict(self.data,**self.scenario,origin_state='SP',destination_state='SP',cfops='5102')
        data.update({'sim-origin_state':'RJ','sim-destination_state':'MG','sim-cfop':'6102','action':'simulate'})
        response=self.client.post(reverse('tax_rule_create'),data)
        self.assertEqual(response.context['form'].instance.origin_state,'SP')
        self.assertEqual(response.context['result']['applicability']['outcome'],'mismatch')
        data['action']='save'
        self.assertEqual(self.client.post(reverse('tax_rule_create'),data).status_code,302)
        rule=TaxCalculationRule.objects.get(company=self.company)
        self.assertEqual((rule.origin_state,rule.destination_state,rule.cfops),('SP','SP','5102'))

    def test_legacy_links_redirect_with_query_and_preserve_posts(self):
        response=self.client.get('/configuracoes/regras-de-impostos/?tax=icms&status=draft')
        self.assertEqual(response.status_code,307)
        self.assertEqual(response.url,'/impostos/?tax=icms&status=draft')
        response=self.client.post('/configuracoes/regras-de-impostos/nova/',self.data)
        self.assertEqual(response.status_code,307)
        self.assertEqual(response.url,reverse('tax_rule_create'))
        self.assertFalse(TaxCalculationRule.objects.exists())
        rule=self.create_rule()
        response=self.client.get(f'/configuracoes/regras-de-impostos/{rule.pk}/')
        self.assertEqual(response.url,reverse('simple_tax_rule_overview',args=[rule.pk]))
        self.assertContains(self.client.get(response.url),'CADASTROS · IMPOSTOS')
    def test_scope_targets_require_selection_and_clear_stale_fields(self):
        for scope, field in [('product','products'),('family','families'),('ncm','ncms')]:
            form=TaxRuleForm(dict(self.data,application_scope=scope),company=self.company)
            self.assertIn(field,form.errors)
        product=Product.objects.create(company=self.company,name='Parafuso',category='Ferragens',ncm='12345678')
        data=dict(self.data,application_scope='product',product=str(product.pk))
        self.assertEqual(self.client.post(reverse('tax_rule_create'),data).status_code,302)
        rule=TaxCalculationRule.objects.get(company=self.company)
        data.update(revision='1',application_scope='family',product_family=product.category,ncms='99999999')
        self.assertEqual(self.client.post(reverse('tax_rule_edit',args=[rule.pk]),data).status_code,302)
        rule.refresh_from_db()
        self.assertEqual((rule.application_scope,rule.product_family,rule.product_id,rule.ncms),('family','FERRAGENS',None,''))
        self.assertEqual(rule.revisions.get(version=1).snapshot['product'],product.pk)

    def test_family_and_ncm_come_from_simulation_product(self):
        product=Product.objects.create(company=self.company,name='Parafuso',category='Ferragens',ncm='1234.56.78')
        other=Product.objects.create(company=self.company,name='Cabo',category='Eletricos',ncm='87654321')
        data=dict(self.data,**self.scenario,action='simulate',application_scope='family',product_family=product.category)
        data['sim-product']=str(product.pk)
        response=self.client.post(reverse('tax_rule_create'),data)
        self.assertEqual(response.context['result']['applicability']['outcome'],'ok')
        data['sim-product']=str(other.pk)
        response=self.client.post(reverse('tax_rule_create'),data)
        self.assertEqual(response.context['result']['applicability']['outcome'],'mismatch')
        data.update(application_scope='ncm',ncms='1234.56.78')
        data['sim-product']=str(product.pk)
        data['sim-ncm']='00000000'
        response=self.client.post(reverse('tax_rule_create'),data)
        self.assertEqual(response.context['result']['applicability']['outcome'],'ok')
        self.assertEqual(response.context['simulation_form'].cleaned_data['ncm'],'12345678')
        product.ncm='';product.save(update_fields=['ncm'])
        data['sim-ncm']='12345678'
        response=self.client.post(reverse('tax_rule_create'),data)
        self.assertEqual(response.context['result']['applicability']['outcome'],'missing')

    def test_manual_family_simulation_and_family_choices_are_company_scoped(self):
        product=Product.objects.create(company=self.company,name='Parafuso',category='Ferragens')
        Product.objects.create(company=self.other,name='Outro',category='Segredo estrangeiro')
        response=self.client.get(reverse('tax_rule_create'))
        self.assertContains(response,'FERRAGENS')
        self.assertNotContains(response,'SEGREDO ESTRANGEIRO')
        data=dict(self.data,**self.scenario,action='simulate',application_scope='family',product_family=product.category)
        data['sim-product_family']=product.category
        response=self.client.post(reverse('tax_rule_create'),data)
        self.assertEqual(response.context['result']['applicability']['outcome'],'ok')
        data['product_family']='SEGREDO ESTRANGEIRO'
        response=self.client.post(reverse('tax_rule_create'),data)
        self.assertIn('families',response.context['form'].errors)

    def test_product_scope_matches_only_selected_product(self):
        first=Product.objects.create(company=self.company,name='A',category='Mesma familia',ncm='12345678')
        second=Product.objects.create(company=self.company,name='B',category='Mesma familia',ncm='12345678')
        data=dict(self.data,**self.scenario,action='simulate',application_scope='product',product=str(first.pk))
        data['sim-product']=str(first.pk)
        response=self.client.post(reverse('tax_rule_create'),data)
        self.assertEqual(response.context['result']['applicability']['outcome'],'ok')
        data['sim-product']=str(second.pk)
        response=self.client.post(reverse('tax_rule_create'),data)
        self.assertEqual(response.context['result']['applicability']['outcome'],'mismatch')

    def test_duplicate_retains_family_scope(self):
        product=Product.objects.create(company=self.company,name='Produto',category='Familia')
        self.client.post(reverse('tax_rule_create'),dict(self.data,application_scope='family',product_family=product.category))
        rule=TaxCalculationRule.objects.get(company=self.company)
        self.client.post(reverse('tax_rule_duplicate',args=[rule.pk]))
        copy=TaxCalculationRule.objects.exclude(pk=rule.pk).get()
        self.assertEqual((copy.application_scope,copy.product_family),('family',product.category))
    def test_multiple_products_and_families_are_saved_simulated_and_versioned(self):
        first=Product.objects.create(company=self.company,name='A',category='Familia A',ncm='12345678')
        second=Product.objects.create(company=self.company,name='B',category='Familia B',ncm='87654321')
        for scope,targets in [('product',{'products':[str(first.pk),str(second.pk)]}),('family',{'families':[first.category,second.category]})]:
            data=dict(self.data,application_scope=scope,name='Multiplos '+scope,**targets)
            response=self.client.post(reverse('tax_rule_create'),data)
            self.assertEqual(response.status_code,302)
            rule=TaxCalculationRule.objects.get(name=data['name'])
            if scope=='product':self.assertEqual(set(rule.product_ids),{first.pk,second.pk})
            else:self.assertEqual(set(rule.product_families),{first.category,second.category})
            snap=rule.revisions.get().snapshot
            self.assertIsInstance(snap['product_ids'],list)
            self.assertIsInstance(snap['product_families'],list)
            for product in [first,second]:
                simulation=dict(data,**self.scenario,action='simulate')
                simulation['sim-product']=str(product.pk)
                response=self.client.post(reverse('tax_rule_create'),simulation)
                self.assertEqual(response.context['result']['applicability']['outcome'],'ok')
            self.client.post(reverse('tax_rule_duplicate',args=[rule.pk]))
            copy=TaxCalculationRule.objects.get(name=rule.name+' (cópia)')
            self.assertEqual((copy.product_ids,copy.product_families),(rule.product_ids,rule.product_families))

    def test_multiple_targets_reject_foreign_items_and_lookup_is_scoped(self):
        own=Product.objects.create(company=self.company,name='Próprio',category='Familia local')
        foreign=Product.objects.create(company=self.other,name='Segredo externo',category='Familia secreta')
        response=self.client.post(reverse('tax_rule_create'),dict(self.data,application_scope='product',products=[str(own.pk),str(foreign.pk)]))
        self.assertIn('products',response.context['form'].errors)
        response=self.client.post(reverse('tax_rule_create'),dict(self.data,application_scope='family',families=[own.category,foreign.category]))
        self.assertIn('families',response.context['form'].errors)
        products=self.client.get(reverse('tax_rule_target_lookup',args=['products'])).json()['results']
        self.assertEqual([item['value'] for item in products],[str(own.pk)])
        families=self.client.get(reverse('tax_rule_target_lookup',args=['families'])).json()['results']
        self.assertEqual([item['value'] for item in families],[own.category])
        self.assertEqual(self.client.get(reverse('tax_rule_target_lookup',args=['bad'])).status_code,404)
        self.assertEqual(self.client.post(reverse('tax_rule_target_lookup',args=['products'])).status_code,405)

    def test_target_lookup_search_and_pagination(self):
        Product.objects.bulk_create([Product(company=self.company,name=f'Produto {index:02}',sku=f'C{index:02}',category='Grupo') for index in range(31)])
        url=reverse('tax_rule_target_lookup',args=['products'])
        first=self.client.get(url).json()
        second=self.client.get(url,{'page':2}).json()
        self.assertEqual((first['total'],len(first['results']),len(second['results'])),(31,30,1))
        self.assertEqual(self.client.get(url,{'q':'C05'}).json()['total'],1)
        self.assertIn('no-store',self.client.get(url).headers['Cache-Control'])
