from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods
from .models import Company, OrderSettings, PaymentCondition, Order
from .views import selected, context


class SequenceForm(forms.Form):
    next_number = forms.IntegerField(label='Próximo número de pedido', min_value=1, max_value=2147483647)


class PaymentForm(forms.ModelForm):
    class Meta:
        model = PaymentCondition
        fields = ['name']
        widgets = {'name':forms.TextInput(attrs={'placeholder':'Ex.: À vista ou 30/60 dias'})}
    def __init__(self,*args,company,**kwargs):
        super().__init__(*args,**kwargs)
        self.company=company
        self.instance.company=company
    def clean_name(self):
        name=self.cleaned_data['name'].strip()
        if any(existing.casefold() == name.casefold() for existing in PaymentCondition.objects.filter(company=self.company).exclude(pk=self.instance.pk).values_list('name', flat=True)):
            raise forms.ValidationError('Já existe uma condição com este nome nesta empresa.')
        return name


@login_required
@require_http_methods(['GET','POST'])
def proposals(request,pk=None):
    company=selected(request)
    if not company:return redirect('companies')
    with transaction.atomic():
        if request.method=='POST':company=Company.objects.select_for_update().get(pk=company.pk)
        settings=OrderSettings.objects.filter(company=company).first()
        condition=get_object_or_404(PaymentCondition,company=company,pk=pk) if pk else None
        action=request.POST.get('action') if request.method=='POST' else None
        sequence_form=SequenceForm(request.POST if action=='sequence' else None,initial={'next_number':settings.next_number if settings else 1})
        condition_form=PaymentForm(request.POST if action=='condition' else None,instance=condition,company=company)
        if request.method=='POST':
            if action=='sequence' and sequence_form.is_valid():
                from django.db.models import Max
                highest=Order.objects.filter(company=company).aggregate(value=Max('number'))['value'] or 0
                if sequence_form.cleaned_data['next_number'] <= highest:
                    sequence_form.add_error('next_number', f'Use um número maior que {highest}, pois os anteriores já foram usados.')
                elif Order.objects.filter(company=company,code=f"PED-{sequence_form.cleaned_data['next_number']:06d}").exists():
                    sequence_form.add_error('next_number','Este código já pertence a um pedido existente.')
                else:
                    OrderSettings.objects.update_or_create(company=company,defaults={'next_number':sequence_form.cleaned_data['next_number']})
                    messages.success(request,'Sequência dos pedidos salva com sucesso.')
                    return redirect('settings_proposals')
            if action=='condition' and condition_form.is_valid():
                condition_form.save()
                messages.success(request,'Condição de pagamento salva com sucesso.')
                return redirect('settings_proposals')
            if action not in ('sequence','condition'):
                messages.error(request,'Selecione uma ação válida.')
    conditions=PaymentCondition.objects.filter(company=company)
    return render(request,'settings/proposals.html',context(company,active='configuracoes',sequence_form=sequence_form,condition_form=condition_form,conditions=conditions,editing=condition))


@login_required
@require_http_methods(['GET','POST'])
def condition_delete(request,pk):
    company=selected(request)
    if not company:return redirect('companies')
    with transaction.atomic():
        if request.method=='POST':Company.objects.select_for_update().get(pk=company.pk)
        item=get_object_or_404(PaymentCondition,company=company,pk=pk)
        if request.method=='POST':
            item.delete()
            messages.success(request,'Condição de pagamento excluída.')
            return redirect('settings_proposals')
    return render(request,'settings/payment_delete.html',context(company,active='configuracoes',item=item))
