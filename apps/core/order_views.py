from decimal import Decimal
from django.core.exceptions import ValidationError
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods
from .models import Order, OrderItem, Company, OrderKanbanColumn, PaymentCondition
from .order_forms import OrderForm, OrderItems
from .views import selected, context


@login_required
@require_http_methods(['GET'])
def order_list(request):
    company = selected(request)
    if not company:
        return redirect('companies')
    query = request.GET.get('q', '').strip()
    orders = Order.objects.filter(company=company)
    if query:
        orders = orders.filter(Q(code__icontains=query) | Q(customer_name__icontains=query))
    return render(request, 'orders/list.html', context(company, active='pedidos', query=query, page_obj=Paginator(orders, 25).get_page(request.GET.get('page'))))


@login_required
@require_http_methods(['GET', 'POST'])
def order_edit(request, pk=None):
    company = selected(request)
    if not company:
        return redirect('companies')
    with transaction.atomic():
        company = Company.objects.select_for_update().get(pk=company.pk)
        order = get_object_or_404(Order.objects.select_for_update().filter(company=company), pk=pk) if pk else Order(company=company)
        form = OrderForm(request.POST if request.method == 'POST' else None, instance=order)
        sets = {kind: OrderItems(request.POST if request.method == 'POST' else None, instance=order, prefix=kind, queryset=order.items.filter(kind=kind) if order.pk else OrderItem.objects.none()) for kind in ['product', 'service']}
        if request.method == 'POST':
            valid = form.is_valid()
            for formset in sets.values():
                valid = formset.is_valid() and valid
            if valid:
                totals = {}
                for kind, formset in sets.items():
                    totals[kind] = sum((f.instance.total for f in formset if f.cleaned_data and not f.cleaned_data.get('DELETE') and f.cleaned_data.get('description')), Decimal('0'))
                total = totals['product'] + totals['service'] + order.freight_amount - order.discount
                if total < 0:
                    form.add_error('discount', 'O desconto não pode ultrapassar o total dos itens e do frete.')
                elif max(total, *totals.values()) > Decimal('999999999999.99'):
                    form.add_error(None, 'O valor total excede o limite do pedido.')
                else:
                    order.products_total = totals['product']
                    order.services_total = totals['service']
                    order.total = total
                    if not order.pk:
                        order.kanban_column = OrderKanbanColumn.objects.filter(company=company).first()
                    try:
                        order.save()
                    except ValidationError as exc:
                        form.add_error(None, exc)
                    else:
                        for kind, formset in sets.items():
                            formset.instance = order
                            items = formset.save(commit=False)
                            for item in formset.deleted_objects:
                                item.delete()
                            for item in items:
                                item.kind = kind
                                item.order = order
                                item.save()
                        messages.success(request, 'Pedido salvo com sucesso.')
                        return redirect('order_edit', pk=order.pk)
        return render(request, 'orders/form.html', context(company, active='pedidos', order=order, form=form, products=sets['product'], services=sets['service'], item_sets=[('product', sets['product']), ('service', sets['service'])], payment_conditions=PaymentCondition.objects.filter(company=company)))
