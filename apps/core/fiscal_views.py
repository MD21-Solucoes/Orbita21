import re
from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q, Value
from django.db.models.functions import Replace
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods
from .models import Company, FiscalCode, Product
from .fiscal_formatting import format_ncm, format_cest, format_cfop
from .views import selected, context


def fiscal_title(kind):
    if kind not in FiscalCode.Kind.values:raise Http404
    return FiscalCode.Kind(kind).label


class FiscalCodeForm(forms.ModelForm):
    class Meta:
        model=FiscalCode
        fields=['code','description']
        widgets={'code':forms.TextInput(attrs={'placeholder':'Código'}),'description':forms.Textarea(attrs={'rows':3,'placeholder':'Descrição (opcional)'})}
    def __init__(self,*args,company,kind,**kwargs):
        super().__init__(*args,**kwargs)
        self.company=company
        self.kind=kind
        self.instance.company=company
        self.instance.kind=kind
        if kind=='ncm':
            self.fields['code'].widget.attrs.update({'data-ncm-mask':'true','placeholder':'0000.00.00','inputmode':'numeric','maxlength':10,'pattern':r'[0-9]{4}\.[0-9]{2}\.[0-9]{2}'})
            try:self.initial['code']=format_ncm(self.initial.get('code',''))
            except forms.ValidationError:pass
        elif kind=='cest':
            self.fields['code'].widget.attrs.update({'data-cest-mask':'true','placeholder':'00.000.00','inputmode':'numeric','maxlength':9,'pattern':r'[0-9]{2}\.[0-9]{3}\.[0-9]{2}'})
            try:self.initial['code']=format_cest(self.initial.get('code',''))
            except forms.ValidationError:pass
        else:
            self.fields['code'].widget.attrs.update({'data-cfop-mask':'true','placeholder':'0000','inputmode':'numeric','maxlength':4,'pattern':r'[0-9]{4}'})
    def clean_code(self):
        code=self.cleaned_data['code'].strip().upper()
        code={'ncm':format_ncm,'cest':format_cest,'cfop':format_cfop}[self.kind](code)
        variants=[code,code.replace('.','')]
        if FiscalCode.objects.filter(company=self.company,kind=self.kind,code__in=variants).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('Este código já está cadastrado nesta empresa.')
        return code


@login_required
@require_GET
def fiscal_home(request):
    company=selected(request)
    if not company:return redirect('companies')
    cards=[{'title':label,'svg_icon':'boxes' if kind=='ncm' else 'invoice','subtitle':f'{FiscalCode.objects.filter(company=company,kind=kind).count()} cadastrados','url':reverse('settings_fiscal_codes',args=[kind])} for kind,label in FiscalCode.Kind.choices]
    return render(request,'settings/home.html',context(company,active='configuracoes',cards=cards,page_title='Parâmetros fiscais',page_subtitle='Cadastre códigos NCM, CEST e CFOP da empresa selecionada.',back_url=reverse('settings_home')))


@login_required
@require_http_methods(['GET','POST'])
def fiscal_codes(request,kind,pk=None):
    title=fiscal_title(kind)
    company=selected(request)
    if not company:return redirect('companies')
    with transaction.atomic():
        if request.method=='POST':company=Company.objects.select_for_update().get(pk=company.pk)
        item=get_object_or_404(FiscalCode,company=company,kind=kind,pk=pk) if pk else None
        form=FiscalCodeForm(request.POST if request.method=='POST' else None,instance=item,company=company,kind=kind)
        if request.method=='POST' and form.is_valid():
            form.save()
            messages.success(request,'Cadastro salvo com sucesso.')
            return redirect('settings_fiscal_codes',kind=kind)
    query=request.GET.get('q','').strip()[:200]
    items=FiscalCode.objects.filter(company=company,kind=kind)
    if query:items=items.filter(Q(code__icontains=query)|Q(description__icontains=query))
    return render(request,'settings/fiscal_codes.html',context(company,active='configuracoes',title=title,kind=kind,form=form,editing=item,query=query,page_obj=Paginator(items,30).get_page(request.GET.get('page'))))


@login_required
@require_http_methods(['GET','POST'])
def fiscal_delete(request,kind,pk):
    title=fiscal_title(kind)
    company=selected(request)
    if not company:return redirect('companies')
    with transaction.atomic():
        if request.method=='POST':Company.objects.select_for_update().get(pk=company.pk)
        item=get_object_or_404(FiscalCode,company=company,kind=kind,pk=pk)
        if request.method=='POST':
            item.delete()
            messages.success(request,'Cadastro excluído com sucesso.')
            return redirect('settings_fiscal_codes',kind=kind)
    return render(request,'settings/fiscal_delete.html',context(company,active='configuracoes',title=title,kind=kind,item=item))


@login_required
@require_GET
def fiscal_lookup(request,kind):
    fiscal_title(kind)
    company=selected(request)
    if not company:return JsonResponse({'error':'Selecione uma empresa.'},status=400)
    query=request.GET.get('q','').strip()[:200]
    items=FiscalCode.objects.filter(company=company,kind=kind)
    if query:
        expression='code'
        for separator in ['.','-','/',' ']:
            expression=Replace(expression,Value(separator),Value(''))
        compact=re.sub(r'[\s./-]','',query)
        predicate=Q(code__icontains=query)|Q(description__icontains=query)
        if compact:predicate|=Q(compact_code__icontains=compact)
        items=items.annotate(compact_code=expression).filter(predicate)
    page=Paginator(items,30).get_page(request.GET.get('page'))
    limit=4 if kind=='cfop' else Product._meta.get_field(kind).max_length
    results=[]
    for item in page:
        value=item.code
        try:
            value={'ncm':format_ncm,'cest':format_cest,'cfop':format_cfop}[kind](value)
            selectable=bool(value) and len(value)<=limit
        except forms.ValidationError:
            value='';selectable=False
        results.append({'id':item.pk,'code':item.code,'description':item.description,'value':value if selectable else '', 'selectable':selectable,'reason':'' if selectable else ('O NCM deve ter 8 dígitos, no formato 0000.00.00.' if kind=='ncm' else 'O CEST deve ter 7 dígitos, no formato 00.000.00.' if kind=='cest' else 'O CFOP deve ter 4 dígitos.')})
    response=JsonResponse({'results':results,'page':page.number,'pages':page.paginator.num_pages,'total':page.paginator.count})
    response['Cache-Control']='private, no-store'
    return response
