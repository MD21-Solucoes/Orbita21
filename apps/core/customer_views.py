import re
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q, Value
from django.db.models.functions import Replace
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods
from .models import Company, Customer, CustomerGroup, CustomerTag, Salesperson, CustomerStatus, CustomerSegment
from .customer_forms import CustomerForm, Contacts
from .views import context, selected


@login_required
@require_http_methods(['GET'])
def customer_list(request):
    company = selected(request)
    if not company:
        return redirect('companies')
    filters = {key: request.GET.get(key, '').strip() for key in ['q', 'name', 'tax_id', 'whatsapp', 'segment', 'salesperson', 'status']}
    customers = Customer.objects.filter(company=company).select_related('salesperson')
    if filters['q']:
        q = filters['q']
        document = re.sub(r'[\s./-]', '', q).upper()
        customers = customers.filter(Q(name__icontains=q) | Q(trading_name__icontains=q) | Q(suggested_name__icontains=q) | Q(tax_id__icontains=document))
    if filters['name']:
        q = filters['name']
        customers = customers.filter(Q(name__icontains=q) | Q(trading_name__icontains=q) | Q(suggested_name__icontains=q))
    if filters['tax_id']:
        customers = customers.filter(tax_id__icontains=re.sub(r'[\s./-]', '', filters['tax_id']).upper())
    if filters['whatsapp']:
        expression = 'whatsapp'
        for char in ' ()-+.':
            expression = Replace(expression, Value(char), Value(''))
        customers = customers.annotate(phone_digits=expression).filter(phone_digits__contains=re.sub(r'\D', '', filters['whatsapp']))
    for field in ['segment', 'status']:
        if filters[field]:
            customers = customers.filter(**{field: filters[field]})
    if filters['salesperson']:
        customers = customers.filter(salesperson__name=filters['salesperson'])
    query_params = request.GET.copy()
    query_params.pop('page', None)
    return render(request, 'customers/list.html', context(company, active='clientes', filters=filters, page_obj=Paginator(customers, 25).get_page(request.GET.get('page')), query_params=query_params.urlencode(), **options(company)))


def options(company):
    segments = sorted(set(CustomerSegment.objects.filter(company=company).values_list('name', flat=True)) | set(Customer.objects.filter(company=company).exclude(segment='').values_list('segment', flat=True)))
    statuses = sorted(set(CustomerStatus.objects.filter(company=company).values_list('name', flat=True)) | set(Customer.objects.filter(company=company).values_list('status', flat=True))) or ['Lead', 'Ativo', 'Inativo']
    return {'segments': segments, 'salespeople': Salesperson.objects.filter(company=company).order_by('name'), 'groups': CustomerGroup.objects.filter(company=company).order_by('name'), 'tags': CustomerTag.objects.filter(company=company).order_by('name'), 'statuses': [(name, name) for name in statuses]}



@login_required
@require_http_methods(['GET', 'POST'])
def customer_edit(request, pk=None):
    company = selected(request)
    if not company:
        return redirect('companies')
    with transaction.atomic():
        if request.method == "POST":
            Company.objects.select_for_update().get(pk=company.pk)
        customer = get_object_or_404(Customer.objects.select_for_update().filter(company=company), pk=pk) if pk else Customer(company=company)
        data = request.POST if request.method == 'POST' else None
        form = CustomerForm(data, instance=customer, company=company)
        formset = Contacts(data, instance=customer, prefix='contacts')
        if request.method == 'POST':
            valid = form.is_valid()
            valid = formset.is_valid() and valid
            if valid:
                customer = form.save()
                formset.instance = customer
                formset.save()
                messages.success(request, 'Cliente salvo com sucesso.')
                return redirect('customer_edit', pk=customer.pk)
        sections = [
            ('main', 'Dados principais', 'building', ['customer_type', 'tax_id', 'suggested_name', 'name', 'trading_name']),
            ('commercial', 'Contato e comercial', 'phone', ['phone', 'whatsapp', 'email', 'website', 'segment', 'salesperson', 'status', 'group', 'tags']),
            ('address', 'Endereço', 'pin', ['postal_code', 'address_line', 'street_number', 'complement', 'neighborhood', 'city', 'state']),
        ]
        return render(request, 'customers/form.html', context(company, active='clientes', customer=customer, form=form, formset=formset, fiscal_fields=[form[name] for name in ['state_registration','municipal_registration','suframa_registration','tax_contributor','fiscal_notes','fiscal_notes_on_invoice']], sections=[{'key': key, 'title': title, 'icon': icon, 'fields': [form[field] for field in names]} for key, title, icon, names in sections], **options(company)))


@login_required
@require_http_methods(['GET'])
def customer_detail(request, pk):
    company = selected(request)
    if not company:
        return redirect('companies')
    customer = get_object_or_404(Customer.objects.filter(company=company).select_related('salesperson', 'group').prefetch_related('contacts', 'tags'), pk=pk)
    return render(request, 'customers/detail.html', context(company, active='clientes', customer=customer))


@login_required
@require_http_methods(['GET', 'POST'])
def customer_delete(request, pk=None):
    company = selected(request)
    if not company:
        return redirect('companies')
    if pk:
        customers = [get_object_or_404(Customer, company=company, pk=pk)]
    else:
        if request.method != 'POST':
            raise Http404
        ids = request.POST.getlist('selected')
        if not ids or len(ids) > 100 or any(not item.isdigit() for item in ids):
            messages.error(request, 'Selecione de 1 a 100 clientes para excluir.')
            return redirect('customer_list')
        customers = list(Customer.objects.filter(company=company, pk__in=ids))
        if len(customers) != len(set(ids)):
            raise Http404
    if request.method == 'POST' and request.POST.get('confirm') == 'yes':
        with transaction.atomic():
            Customer.objects.filter(company=company, pk__in=[c.pk for c in customers]).delete()
        messages.success(request, 'Clientes excluídos com sucesso.')
        return redirect('customer_list')
    return render(request, 'customers/delete.html', context(company, active='clientes', customers=customers))
