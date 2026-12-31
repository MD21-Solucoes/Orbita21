from copy import copy
from decimal import Decimal, ROUND_HALF_UP
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_GET
from .models import Company
from .tax_rule_models import TaxCalculationRule
from .tax_rule_forms import SimulationForm, CALCULATION_FIELDS
from .tax_rule_engine import simulate, applicability, rule_formulas, FormulaError
from .simple_tax_forms import RuleSetupForm, TaxComponentForm, CARDS, CARD_INFO, PARAM_FIELDS, STATE_COMPONENTS
from .tax_rule_views import revision_snapshot
from .views import selected,context

SETUP_FIELDS=['name','status','valid_from','valid_until','description']
TARGET_FIELDS=['application_scope','products','families','ncms']

def regime_notice(request,company):
    return render(request,'taxes/rules/regime_notice.html',context(company,active='impostos'),status=403)

def scoped_rule(company,pk,lock=False):
    items=TaxCalculationRule.objects.select_for_update() if lock else TaxCalculationRule.objects
    return get_object_or_404(items,company=company,tax_regime=company.tax_regime,pk=pk)

@login_required
@require_http_methods(['GET','POST'])
def rule_setup(request,pk=None):
    company=selected(request)
    if not company:return redirect('companies')
    if company.tax_regime!='simples':return regime_notice(request,company)
    rule=scoped_rule(company,pk) if pk else TaxCalculationRule(company=company,tax_regime=company.tax_regime)
    form=RuleSetupForm(company=company,instance=rule)
    status=200
    if request.method=='POST':
        with transaction.atomic():
            if pk:rule=scoped_rule(company,pk,lock=True)
            form=RuleSetupForm(request.POST,company=company,instance=rule)
            if form.is_valid():
                if form.cleaned_data['revision']!=rule.version:
                    form.add_error(None,'Esta regra foi alterada em outra aba. Reabra o cadastro para continuar.');status=409
                else:
                    rule=form.save(commit=False);rule.tax_regime=company.tax_regime;rule.version+=1;rule.save()
                    revision_snapshot(rule,request.user)
                    messages.success(request,'Dados da regra salvos. Configure os tributos do Simples Nacional nos cards abaixo.')
                    return redirect('simple_tax_rule_overview',pk=rule.pk)
    return render(request,'taxes/simple/setup.html',context(company,active='impostos',rule=rule,form=form,setup_fields=[form[name] for name in SETUP_FIELDS],target_fields=[form[name] for name in TARGET_FIELDS]),status=status)

@login_required
@require_GET
def rule_overview(request,pk):
    company=selected(request)
    if not company:return redirect('companies')
    if company.tax_regime!='simples':return regime_notice(request,company)
    rule=scoped_rule(company,pk)
    cards=[]
    for key,title,subtitle in CARDS:
        config=rule.tax_configurations.get(key)
        cards.append({'key':key,'title':title,'subtitle':subtitle,'configured':config is not None,'enabled':bool(config and config.get('enabled')),'reserved':key=='reform','url':reverse('simple_tax_component',args=[rule.pk,key])})
    tab='calculations' if request.GET.get('tab')=='calculations' else 'parameters'
    calculation_cards=[{**card,'url':card['url']+'#calculo'} for card in cards if card['key'] not in {'cfop','adjustments','reform'}]
    return render(request,'taxes/simple/overview.html',context(company,active='impostos',rule=rule,cards=cards,calculation_cards=calculation_cards,tab=tab,history=rule.revisions.select_related('created_by')[:10]))

def component_applicability(rule,kind,parameters,scenario):
    result=applicability(rule,scenario)
    if kind in STATE_COMPONENTS and parameters.get('state_scope')=='selected':
        expected=parameters.get('destination_states') or []
        actual=scenario.get('destination_state')
        result['checks'].append({'label':'Estados de destino deste tributo','state':'missing' if not actual else 'ok' if actual in expected else 'mismatch','expected':', '.join(expected),'actual':actual or 'Não informado'})
        states=[item['state'] for item in result['checks']]
        result['outcome']='mismatch' if 'mismatch' in states else 'missing' if 'missing' in states else 'ok'
    return result

def component_result(rule,kind,parameters,scenario):
    if kind=='cfop':return {'metadata':True,'cfops':parameters.get('cfops',''),'csosn':parameters.get('csosn',''),'applicability':component_applicability(rule,kind,parameters,scenario)}
    if kind=='adjustments':return {'adjustment':True,'amount':parameters.get('adjustment_value',Decimal('0'))}
    proxy=copy(rule)
    for name in CALCULATION_FIELDS:
        value=parameters.get(name,getattr(proxy,name))
        if name in {'rate','reduction','unit_amount'}:value=Decimal(value or '0')
        setattr(proxy,name,value)
    if proxy.calculation_mode=='guided':
        if kind=='difal':proxy.rate=parameters['internal_rate']-parameters['interstate_rate']
        if kind=='ibpt':proxy.rate=sum(parameters[name] for name in ['federal_rate','state_rate','municipal_rate'])
        if kind=='icms_st':
            base,_=rule_formulas(proxy)
            proxy.calculation_mode='advanced'
            proxy.base_formula=f"({base}) * (1 + {format(parameters['mva'],'f')} / 100)"
            proxy.amount_formula=f"BASE_REDUZIDA * ALIQUOTA / 100 - {format(scenario.get('ICMS_PROPRIO') or Decimal('0'),'f')}"
    result=simulate(proxy,scenario)
    if kind=='icms':result['credit']=(result['reduced']*parameters['credit_rate']/100).quantize(Decimal('0.01'),rounding=ROUND_HALF_UP)
    result['applicability']=component_applicability(rule,kind,parameters,scenario)
    return result

@login_required
@require_http_methods(['GET','POST'])
def component_edit(request,pk,kind):
    company=selected(request)
    if not company:return redirect('companies')
    if company.tax_regime!='simples':return regime_notice(request,company)
    rule=scoped_rule(company,pk)
    if kind not in CARD_INFO:
        from django.http import Http404
        raise Http404
    if kind=='reform':
        return render(request,'taxes/simple/reform.html',context(company,active='impostos',rule=rule),status=403 if request.method=='POST' else 200)
    initial={**rule.tax_configurations.get(kind,{}),'revision':rule.version}
    form=TaxComponentForm(kind=kind,initial=initial)
    simulation=SimulationForm(company=company,prefix='sim')
    result=None;status=200
    if request.method=='POST':
        with transaction.atomic():
            rule=scoped_rule(company,pk,lock=True)
            form=TaxComponentForm(request.POST,kind=kind)
            valid=form.is_valid()
            if valid and form.cleaned_data['revision']!=rule.version:
                form.add_error(None,'A regra foi alterada em outra aba. Reabra este card antes de continuar.');valid=False;status=409
            action=request.POST.get('action')
            if action=='save' and valid:
                config={name:(str(value) if isinstance(value,Decimal) else value) for name,value in form.cleaned_data.items() if name!='revision'}
                rule.tax_configurations={**rule.tax_configurations,kind:config}
                if kind=='cfop':
                    rule.cfops=config.get('cfops','') if config.get('enabled') else ''
                    rule.fiscal_code=config.get('csosn','') if config.get('enabled') else ''
                rule.version+=1;rule.save();revision_snapshot(rule,request.user)
                messages.success(request,'Parâmetros salvos nesta regra. O histórico de versões foi preservado.')
                return redirect('simple_tax_rule_overview',pk=rule.pk)
            if action=='simulate':
                simulation=SimulationForm(request.POST,company=company,prefix='sim')
                simulation_valid=simulation.is_valid()
                if valid and simulation_valid:
                    try:result=component_result(rule,kind,form.cleaned_data,simulation.cleaned_data)
                    except FormulaError as error:simulation.add_error(None,str(error))
            elif action!='save':
                form.add_error(None,'Ação inválida.');status=400
    numeric=['VALOR_PRODUTOS','FRETE','SEGURO','OUTRAS_DESPESAS','DESCONTO','QUANTIDADE']+(['ICMS_PROPRIO'] if kind=='icms_st' else [])
    return render(request,'taxes/simple/component.html',context(company,active='impostos',rule=rule,kind=kind,title=CARD_INFO[kind][0],form=form,parameter_fields=[form[name] for name in ['enabled']+PARAM_FIELDS[kind]],state_fields=[form[name] for name in ['state_scope','destination_states'] if name in form.fields],calculation_fields=[form[name] for name in CALCULATION_FIELDS if name in form.fields],simulation_form=simulation,simulation_values=[simulation[name] for name in numeric],simulation_conditions=[simulation[name] for name in ['operation_date','tax_regime','origin_state','destination_state','operation','recipient','cfop','ncm','product','product_family']],simulation_products={str(item.pk):{'family':item.category.strip(),'ncm':item.ncm or ''} for item in simulation.fields['product'].queryset},result=result),status=status)
