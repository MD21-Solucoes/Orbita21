from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q,Count
from django.db.models.deletion import ProtectedError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404,redirect,render
from django.urls import reverse
from django.views.decorators.http import require_GET,require_POST,require_http_methods
from .models import Company,Order,OrderKanbanColumn,CustomerGroup
from .kanban_forms import ColumnForm
from .views import selected,context

@login_required
@require_GET
def settings_home(request):
    company=selected(request)
    if not company:return redirect('companies')
    cards=[
        {'title':'Regras de cálculo de impostos','svg_icon':'invoice','subtitle':'Fórmulas, aplicação e simulação','url':reverse('tax_rule_list')},
        {'title':'Minha empresa','svg_icon':'building','subtitle':'Dados cadastrais e certificado digital','url':reverse('settings_company')},
        {'title':'Grupos','icon':'grupo','subtitle':f'{CustomerGroup.objects.filter(company=company).count()} cadastrados','url':reverse('settings_groups')},
        {'title':'Cadastros','icon':'cadastro','subtitle':'Status, tags, segmento e vendedor','url':reverse('settings_registrations')},
        {'title':'Kan Ban','icon':'kanban','subtitle':'Colunas do Kanban de pedidos','url':reverse('commercial_settings')},
        {'title':'Pedidos de venda','icon':'propostas','subtitle':'Numeração e condições de pagamento','url':reverse('settings_proposals')},
        {'title':'Parâmetros','icon':'parametro','subtitle':'Parâmetros do sistema','url':reverse('settings_parameters')},
        {'title':'Parâmetros fiscais','svg_icon':'invoice','subtitle':'NCM, CEST e CFOP','url':reverse('settings_fiscal_home')},
    ]
    return render(request,'settings/home.html',context(company,active='configuracoes',cards=cards))

@login_required
@require_http_methods(['GET','POST'])
def commercial_settings(request):
    return column_edit(request)

@login_required
@require_http_methods(['GET','POST'])
def column_edit(request,pk=None):
    company=selected(request)
    if not company:return redirect('companies')
    with transaction.atomic():
        if request.method=='POST':
            company=Company.objects.select_for_update().get(pk=company.pk)
        column=get_object_or_404(OrderKanbanColumn,company=company,pk=pk) if pk else OrderKanbanColumn(company=company)
        form=ColumnForm(request.POST if request.method=='POST' else None,instance=column,company=company)
        if request.method=='POST' and form.is_valid():
            ordered=list(OrderKanbanColumn.objects.filter(company=company).exclude(pk=column.pk))
            first_column=not ordered and not column.pk
            column=form.save()
            ordered.insert(form.cleaned_data['position']-1,column)
            for index,item in enumerate(ordered,1):item.position=index
            OrderKanbanColumn.objects.bulk_update(ordered,['position'])
            if first_column:
                Order.objects.filter(company=company,kanban_column__isnull=True).update(kanban_column=column)
            messages.success(request,'Coluna salva com sucesso.')
            return redirect('commercial_settings')
    columns=OrderKanbanColumn.objects.filter(company=company).annotate(order_count=Count('orders'))
    return render(request,'settings/commercial.html',context(company,active='configuracoes',form=form,column=column,columns=columns))

@login_required
@require_http_methods(['GET','POST'])
def column_delete(request,pk):
    company=selected(request)
    if not company:return redirect('companies')
    with transaction.atomic():
        if request.method=='POST':company=Company.objects.select_for_update().get(pk=company.pk)
        column=get_object_or_404(OrderKanbanColumn,company=company,pk=pk)
        count=column.orders.count()
        if request.method=='POST':
            if count:
                messages.error(request,'Mova os pedidos para outra coluna antes de excluir esta coluna.')
                return redirect('commercial_settings')
            try:column.delete()
            except ProtectedError:
                messages.error(request,'Esta coluna possui pedidos e não pode ser excluída.')
                return redirect('commercial_settings')
            ordered=list(OrderKanbanColumn.objects.filter(company=company))
            for index,item in enumerate(ordered,1):item.position=index
            if ordered:OrderKanbanColumn.objects.bulk_update(ordered,['position'])
            messages.success(request,'Coluna excluída. Os pedidos foram preservados.')
            return redirect('commercial_settings')
    return render(request,'settings/column_delete.html',context(company,active='configuracoes',column=column,order_count=count))

@login_required
@require_GET
def order_kanban(request):
    company=selected(request)
    if not company:return redirect('companies')
    columns=list(OrderKanbanColumn.objects.filter(company=company))
    query=request.GET.get('q','').strip()[:200]
    status=request.GET.get('status','')
    orders=Order.objects.filter(company=company).select_related('kanban_column')
    if query:orders=orders.filter(Q(code__icontains=query)|Q(customer_name__icontains=query)|Q(seller__icontains=query))
    if status in Order.Status.values:orders=orders.filter(status=status)
    else:status=''
    board=[{'id':str(c.pk),'name':c.name,'score':c.score,'cards':[],'total':Decimal('0')} for c in columns]
    index={lane['id']:lane for lane in board}
    unassigned={'id':'','name':'Sem coluna','cards':[],'total':Decimal('0')}
    total=Decimal('0');count=0
    for order in orders:
        lane=index.get(str(order.kanban_column_id),unassigned)
        lane['cards'].append(order);lane['total']+=order.total
        total+=order.total;count+=1
    if unassigned['cards'] or not columns:board.insert(0,unassigned)
    return render(request,'orders/kanban.html',context(company,active='kanban',columns=columns,board=board,query=query,status=status,statuses=Order.Status.choices,total_count=count,total_amount=total))

@login_required
@require_POST
def order_move(request,pk):
    company=selected(request)
    if not company:return redirect('companies')
    ajax=request.headers.get('X-Requested-With')=='XMLHttpRequest'
    def invalid(message,status=400):
        if ajax:return JsonResponse({'error':message},status=status)
        messages.error(request,message)
        return redirect('order_kanban')
    def identifier(value):
        if value=='':return None
        if not value.isdecimal():raise ValueError
        return int(value)
    try:
        if 'expected_column' not in request.POST or 'column' not in request.POST:raise ValueError
        source=identifier(request.POST['expected_column']);destination=identifier(request.POST['column'])
    except (ValueError,TypeError):return invalid('Informe uma coluna válida.')
    with transaction.atomic():
        Company.objects.select_for_update().get(pk=company.pk)
        order=get_object_or_404(Order.objects.select_for_update(),company=company,pk=pk)
        column=get_object_or_404(OrderKanbanColumn,company=company,pk=destination) if destination is not None else None
        if order.kanban_column_id!=source:
            return invalid('Este pedido já foi movido. Atualize o quadro antes de tentar novamente.',409)
        order.kanban_column=column
        order.save(update_fields=['kanban_column','updated_at'])
    if ajax:return JsonResponse({'ok':True})
    messages.success(request,'Pedido movido com sucesso.')
    return redirect('order_kanban')
