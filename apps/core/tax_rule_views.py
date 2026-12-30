from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.forms.models import model_to_dict
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from .models import Company
from .tax_rule_models import TaxCalculationRule, TaxRuleRevision
from .tax_rule_forms import TaxRuleForm, SimulationForm, GENERAL_FIELDS, APPLICATION_FIELDS, CALCULATION_FIELDS
from .tax_rule_engine import simulate, applicability, rule_formulas, FormulaError
from .views import selected, context


def revision_snapshot(rule, user):
    snapshot = {}
    for field in rule._meta.concrete_fields:
        value = getattr(rule, field.attname)
        if field.name in {'id','company','created_at','updated_at'}: continue
        snapshot[field.name] = value if value is None or type(value) in (str,int,bool,list,dict) else str(value)
    base, amount = rule_formulas(rule)
    snapshot.update(effective_base_formula=base, effective_amount_formula=amount)
    TaxRuleRevision.objects.create(rule=rule, version=rule.version, snapshot=snapshot, created_by=user)


@login_required
@require_GET
def rule_list(request):
    company = selected(request)
    if not company: return redirect('companies')
    query = request.GET.get('q','').strip()
    tax = request.GET.get('tax','')
    status = request.GET.get('status','')
    items = TaxCalculationRule.objects.filter(company=company,tax_regime=company.tax_regime) if company.tax_regime in {'simples','presumido','real'} else TaxCalculationRule.objects.none()
    if query: items = items.filter(Q(name__icontains=query)|Q(description__icontains=query))
    if tax: items = items.filter(Q(tax=tax)|Q(tax_configurations__has_key=tax))
    if status: items = items.filter(status=status)
    page = Paginator(items,30).get_page(request.GET.get('page'))
    filters = request.GET.copy(); filters.pop('page',None)
    return render(request,'taxes/rules/list.html',context(company,active='impostos',regime_label=company.get_tax_regime_display() if company.tax_regime else 'Regime não informado',simple_available=company.tax_regime=='simples',page_obj=page,query=query,tax=tax,status=status,taxes=TaxCalculationRule.TAXES,statuses=TaxCalculationRule.STATUSES,query_params=filters.urlencode()))


@login_required
@require_http_methods(['GET','POST'])
def rule_edit(request, pk=None):
    company = selected(request)
    if not company: return redirect('companies')
    if company.tax_regime != 'simples': return render(request,'taxes/rules/regime_notice.html',context(company,active='impostos'),status=403)
    rule = get_object_or_404(TaxCalculationRule,company=company,tax_regime=company.tax_regime,pk=pk) if pk else TaxCalculationRule(company=company)
    form = TaxRuleForm(company=company,instance=rule)
    simulation = SimulationForm(company=company,prefix='sim')
    result = None
    tab = 'general'
    response_status = 200
    if request.method == 'POST':
        action = request.POST.get('action')
        if action not in {'save','simulate'}: return redirect('tax_rule_list')
        with transaction.atomic():
            if pk: rule = get_object_or_404(TaxCalculationRule.objects.select_for_update(),company=company,tax_regime=company.tax_regime,pk=pk)
            form = TaxRuleForm(request.POST,company=company,instance=rule)
            valid = form.is_valid()
            if valid and form.cleaned_data['revision'] != rule.version:
                form.add_error(None,'Esta regra foi alterada em outra aba. Reabra o cadastro antes de salvar ou simular.')
                valid = False; response_status = 409
            if action == 'save' and valid:
                rule = form.save(commit=False)
                rule.version += 1
                rule.save()
                revision_snapshot(rule,request.user)
                messages.success(request,'Regra salva com sucesso. A integração com o emissor será realizada em uma próxima etapa.')
                return redirect('simple_tax_rule_overview',pk=rule.pk)
            if action == 'simulate':
                tab = 'simulation'
                simulation = SimulationForm(request.POST,company=company,prefix='sim')
                simulation_valid = simulation.is_valid()
                if valid and simulation_valid:
                    try:
                        result = simulate(form.instance,simulation.cleaned_data)
                        result['applicability'] = applicability(form.instance,simulation.cleaned_data)
                    except FormulaError as error:
                        simulation.add_error(None,str(error))
            if form.errors:
                if any(name in form.errors for name in GENERAL_FIELDS): tab = 'general'
                elif any(name in form.errors for name in APPLICATION_FIELDS): tab = 'application'
                elif any(name in form.errors for name in CALCULATION_FIELDS): tab = 'calculation'
            if action == 'save': simulation = SimulationForm(request.POST,company=company,prefix='sim')
    history = rule.revisions.select_related('created_by')[:10] if rule.pk else []
    return render(request,'taxes/rules/form.html',context(company,active='impostos',rule=rule,form=form,simulation_form=simulation,simulation_products={str(item.pk):{'family':item.category.strip(),'ncm':item.ncm or ''} for item in simulation.fields['product'].queryset},result=result,tab=tab,simulation_condition_errors=any(simulation[name].errors for name in ['operation_date','tax_regime','origin_state','destination_state','operation','recipient','cfop','ncm','product','product_family']) if request.method == 'POST' and request.POST.get('action') == 'simulate' else False,general_fields=[form[name] for name in GENERAL_FIELDS],application_fields=[form[name] for name in APPLICATION_FIELDS],calculation_fields=[form[name] for name in CALCULATION_FIELDS],simulation_values=[simulation[name] for name in ['VALOR_PRODUTOS','FRETE','SEGURO','OUTRAS_DESPESAS','DESCONTO','QUANTIDADE']],simulation_conditions=[simulation[name] for name in ['operation_date','tax_regime','origin_state','destination_state','operation','recipient','cfop','ncm','product','product_family']],history=history),status=response_status)


@login_required
@require_POST
def rule_duplicate(request, pk):
    company = selected(request)
    if not company: return redirect('companies')
    if company.tax_regime != 'simples': return render(request,'taxes/rules/regime_notice.html',context(company,active='impostos'),status=403)
    with transaction.atomic():
        original = get_object_or_404(TaxCalculationRule.objects.select_for_update(),company=company,tax_regime=company.tax_regime,pk=pk)
        values = model_to_dict(original,exclude=['id','company','version'])
        values['product_id'] = values.pop('product')
        values.update(name=(original.name[:140]+' (cópia)'),status='draft',version=1)
        rule = TaxCalculationRule.objects.create(company=company,**values)
        revision_snapshot(rule,request.user)
    messages.success(request,'Cópia criada como rascunho.')
    return redirect('simple_tax_rule_overview',pk=rule.pk)


@login_required
@require_POST
def rule_deactivate(request, pk):
    company = selected(request)
    if not company: return redirect('companies')
    if company.tax_regime != 'simples': return render(request,'taxes/rules/regime_notice.html',context(company,active='impostos'),status=403)
    with transaction.atomic():
        rule = get_object_or_404(TaxCalculationRule.objects.select_for_update(),company=company,tax_regime=company.tax_regime,pk=pk)
        if str(rule.version) != request.POST.get('revision'):
            messages.error(request,'A regra foi alterada. Atualize a lista e tente novamente.')
        elif rule.status != 'inactive':
            rule.status = 'inactive'; rule.version += 1
            rule.save(update_fields=['status','version','updated_at'])
            revision_snapshot(rule,request.user)
            messages.success(request,'Regra inativada. O histórico foi preservado.')
    return redirect('tax_rule_list')


@login_required
@require_http_methods(['GET', 'POST'])
def legacy_redirect(request, legacy_path=''):
    target = reverse('tax_rule_list') + legacy_path
    if request.method=='POST' and request.POST.get('tax'):
        if legacy_path=='nova/':target=reverse('tax_rule_create')
        elif legacy_path.strip('/').isdigit():target=reverse('tax_rule_edit',args=[int(legacy_path.strip('/'))])
    query = request.META.get('QUERY_STRING')
    if query:
        target += '?' + query
    return redirect(target, preserve_request=True)

@login_required
@require_GET
def target_lookup(request, kind):
    from django.http import JsonResponse, Http404
    from django.db.models import Count
    from .models import Product
    from .tax_rule_forms import family_choices
    company = selected(request)
    if not company: return JsonResponse({'error':'Selecione uma empresa.'},status=400)
    query = request.GET.get('q','').strip()[:200]
    if kind == 'products':
        items = Product.objects.filter(company=company,is_active=True)
        if query: items = items.filter(Q(name__icontains=query)|Q(sku__icontains=query))
        page = Paginator(items.order_by('name','pk'),30).get_page(request.GET.get('page'))
        results = [{'id':item.pk,'code':item.sku or str(item.pk),'description':item.name,'value':str(item.pk),'selectable':True} for item in page]
    elif kind == 'families':
        counts = {}
        for item in Product.objects.filter(company=company,is_active=True).exclude(category='').values('category').annotate(total=Count('pk')):
            key = item['category'].strip().casefold()
            counts[key] = counts.get(key,0) + item['total']
        items = [(value,label) for value,label in family_choices(company)[1:] if query.casefold() in label.casefold()]
        page = Paginator(items,30).get_page(request.GET.get('page'))
        results = [{'id':value,'code':label,'description':f"{counts.get(value.casefold(),0)} produto(s)",'value':value,'selectable':True} for value,label in page]
    else: raise Http404
    response = JsonResponse({'results':results,'page':page.number,'pages':page.paginator.num_pages,'total':page.paginator.count})
    response['Cache-Control']='private, no-store'
    return response
