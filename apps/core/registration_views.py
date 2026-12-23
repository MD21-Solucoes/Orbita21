import re
from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods
from .models import Company, Customer, CustomerStatus, CustomerSegment, CustomerTag, Salesperson
from .views import selected, context

REGISTRATIONS = {
    'status': (CustomerStatus, 'Status', 'status', ['name', 'color']),
    'tag': (CustomerTag, 'Tags', 'tags', ['name', 'color']),
    'segment': (CustomerSegment, 'Segmento', 'segmento', ['name']),
    'salesperson': (Salesperson, 'Vendedor', 'vendedor', ['name', 'email', 'phone']),
}


def definition(kind):
    if kind not in REGISTRATIONS:
        raise Http404
    return REGISTRATIONS[kind]


def form_for(kind, company, data=None, instance=None):
    model, title, icon, fields = definition(kind)
    class RegistrationForm(forms.ModelForm):
        class Meta:
            pass
        def clean_name(self):
            name = self.cleaned_data['name'].strip()
            if any(existing.casefold() == name.casefold() for existing in model.objects.filter(company=company).exclude(pk=self.instance.pk).values_list('name', flat=True)):
                raise forms.ValidationError('Já existe um cadastro com este nome nesta empresa.')
            return name
        def clean(self):
            values=super().clean()
            if 'color' in fields and not re.fullmatch(r'#[0-9a-fA-F]{6}', values.get('color', '')):
                self.add_error('color', 'Informe uma cor no formato #RRGGBB.')
            return values
    form_class=forms.modelform_factory(model, form=RegistrationForm, fields=fields,
        labels={'name':'Nome','email':'E-mail','phone':'Telefone','color':'Cor'},
        widgets={'color':forms.TextInput(attrs={'type':'color'}),'name':forms.TextInput(attrs={'placeholder':'Nome'})})
    form=form_class(data, instance=instance)
    form.instance.company=company
    return form


@login_required
@require_GET
def registrations(request):
    company=selected(request)
    if not company: return redirect('companies')
    cards=[{'title':title,'icon':icon,'subtitle':f'{model.objects.filter(company=company).count()} cadastrados','url':reverse('settings_registration',args=[kind])} for kind,(model,title,icon,fields) in REGISTRATIONS.items()]
    return render(request,'settings/home.html',context(company,active='configuracoes',cards=cards,page_title='Cadastros',back_url=reverse('settings_home')))


@login_required
@require_http_methods(['GET','POST'])
def registration(request,kind,pk=None):
    model,title,icon,fields=definition(kind)
    company=selected(request)
    if not company:return redirect('companies')
    with transaction.atomic():
        if request.method=='POST': company=Company.objects.select_for_update().get(pk=company.pk)
        item=get_object_or_404(model,company=company,pk=pk) if pk else None
        old_name=item.name if item else None
        form=form_for(kind,company,request.POST if request.method=='POST' else None,item)
        if request.method=='POST' and form.is_valid():
            saved=form.save()
            if item and old_name != saved.name and kind in ('status','segment'):
                Customer.objects.filter(company=company,**{kind:old_name}).update(**{kind:saved.name})
            messages.success(request,'Cadastro salvo com sucesso.')
            return redirect('settings_registration',kind=kind)
    items=model.objects.filter(company=company).order_by('name','pk')
    return render(request,'settings/registration.html',context(company,active='configuracoes',title=title,kind=kind,form=form,items=items,editing=item))


def in_use(company,kind,item):
    field={'tag':'tags','salesperson':'salesperson','status':'status','segment':'segment'}[kind]
    return Customer.objects.filter(company=company,**{field:item.name if kind in ('status','segment') else item}).exists()


@login_required
@require_http_methods(['GET','POST'])
def registration_delete(request,kind,pk):
    model,title,icon,fields=definition(kind)
    company=selected(request)
    if not company:return redirect('companies')
    with transaction.atomic():
        if request.method=='POST':company=Company.objects.select_for_update().get(pk=company.pk)
        item=get_object_or_404(model,company=company,pk=pk)
        used=in_use(company,kind,item)
        if request.method=='POST':
            if used:messages.error(request,'Este cadastro está em uso. Altere os clientes vinculados antes de excluir.')
            else:
                item.delete()
                messages.success(request,'Cadastro excluído com sucesso.')
            return redirect('settings_registration',kind=kind)
    return render(request,'settings/registration_delete.html',context(company,active='configuracoes',title=title,kind=kind,item=item,used=used))


@login_required
@require_GET
def parameters(request):
    company=selected(request)
    if not company:return redirect('companies')
    cards=[{'title':'Cadastros','icon':'cadastro','subtitle':'Status, tags, segmento e vendedor','url':reverse('settings_registrations')},{'title':'Kan Ban','icon':'kanban','subtitle':'Colunas, posição e pontuação','url':reverse('commercial_settings')},{'title':'Pedidos de venda','icon':'propostas','subtitle':'Numeração e condições de pagamento','url':reverse('settings_proposals')}]
    return render(request,'settings/home.html',context(company,active='configuracoes',cards=cards,page_title='Parâmetros',back_url=reverse('settings_home')))
