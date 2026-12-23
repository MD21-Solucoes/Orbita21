from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods
from .models import Company, CustomerGroup
from .views import selected, context


class GroupForm(forms.ModelForm):
    name = forms.CharField(label='Nome', max_length=120, widget=forms.TextInput(attrs={'placeholder':'Nome'}))
    class Meta:
        model = CustomerGroup
        fields = ['name']
    def __init__(self, *args, company, **kwargs):
        super().__init__(*args, **kwargs)
        self.company = company
        self.instance.company = company
    def clean_name(self):
        name = self.cleaned_data['name'].strip()
        if any(existing.casefold() == name.casefold() for existing in CustomerGroup.objects.filter(company=self.company).exclude(pk=self.instance.pk).values_list('name', flat=True)):
            raise forms.ValidationError('Já existe um grupo com este nome nesta empresa.')
        return name


@login_required
@require_http_methods(['GET', 'POST'])
def groups(request, pk=None):
    company = selected(request)
    if not company:
        return redirect('companies')
    with transaction.atomic():
        if request.method == 'POST':
            company = Company.objects.select_for_update().get(pk=company.pk)
        group = get_object_or_404(CustomerGroup, company=company, pk=pk) if pk else None
        form = GroupForm(request.POST if request.method == 'POST' else None, instance=group, company=company)
        if request.method == 'POST' and form.is_valid():
            form.save()
            messages.success(request, 'Grupo atualizado com sucesso.' if group else 'Grupo cadastrado com sucesso.')
            return redirect('settings_groups')
    items = CustomerGroup.objects.filter(company=company).order_by('name', 'pk')
    return render(request, 'settings/groups.html', context(company, active='configuracoes', form=form, items=items, editing=group))


@login_required
@require_http_methods(['GET', 'POST'])
def group_delete(request, pk):
    company = selected(request)
    if not company:
        return redirect('companies')
    with transaction.atomic():
        if request.method == 'POST':
            company = Company.objects.select_for_update().get(pk=company.pk)
        group = get_object_or_404(CustomerGroup, company=company, pk=pk)
        linked_count = group.customer_set.count()
        if request.method == 'POST':
            group.delete()
            messages.success(request, 'Grupo excluído. Os cadastros dos clientes foram preservados.')
            return redirect('settings_groups')
    return render(request, 'settings/group_delete.html', context(company, active='configuracoes', group=group, linked_count=linked_count))
