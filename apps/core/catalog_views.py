from pathlib import Path
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods
from .models import Product, Service
from .catalog_forms import ProductForm, ServiceForm
from .views import selected, context


@login_required
@require_GET
def product_list(request):
    company=selected(request)
    if not company:return redirect('companies')
    query=request.GET.get('q','').strip()
    items=Product.objects.filter(company=company,is_active=True)
    if query:items=items.filter(Q(name__icontains=query)|Q(sku__icontains=query)|Q(category__icontains=query))
    return render(request,'products/list.html',context(company,active='produtos',page_obj=Paginator(items.order_by('name','pk'),30).get_page(request.GET.get('page')),query=query))


@login_required
@require_http_methods(['GET','POST'])
def product_form(request,pk=None):
    company=selected(request)
    if not company:return redirect('companies')
    product=get_object_or_404(Product,company=company,is_active=True,pk=pk) if pk else Product(company=company)
    form=ProductForm(request.POST if request.method=='POST' else None,request.FILES or None,instance=product)
    fiscal_names=['ncm','sped_item','merchandise_origin','cest','ean_gtin']
    if request.method=='POST' and form.is_valid():
        form.save()
        messages.success(request,'Salvo com sucesso')
        return redirect('product_list')
    return render(request,'products/form.html',context(company,active='produtos',form=form,product=product,main_fields=[form[name] for name in form.fields if name not in fiscal_names],fiscal_fields=[form[name] for name in fiscal_names]))


@login_required
@require_GET
def product_image(request,pk):
    company=selected(request)
    if not company:return redirect('companies')
    product=get_object_or_404(Product,company=company,is_active=True,pk=pk)
    if not product.image:raise Http404
    try:image=product.image.open('rb')
    except FileNotFoundError:raise Http404
    response=FileResponse(image,content_type={'.jpg':'image/jpeg','.jpeg':'image/jpeg','.png':'image/png','.webp':'image/webp'}.get(Path(product.image.name).suffix.lower(),'application/octet-stream'))
    response['Cache-Control']='private, no-store'
    return response


@login_required
@require_GET
def service_list(request):
    company=selected(request)
    if not company:return redirect('companies')
    query=request.GET.get('q','').strip()
    items=Service.objects.filter(company=company,is_active=True)
    if query:items=items.filter(Q(name__icontains=query)|Q(code__icontains=query)|Q(category__icontains=query))
    return render(request,'services/list.html',context(company,active='servicos',page_obj=Paginator(items.order_by('name','pk'),30).get_page(request.GET.get('page')),query=query))


@login_required
@require_http_methods(['GET','POST'])
def service_form(request,pk=None):
    company=selected(request)
    if not company:return redirect('companies')
    service=get_object_or_404(Service,company=company,is_active=True,pk=pk) if pk else Service(company=company)
    form=ServiceForm(request.POST if request.method=='POST' else None,instance=service)
    fiscal_names=['nbs_code','taxation_type','municipal_service_code','iss_rate']
    if request.method=='POST' and form.is_valid():
        form.save()
        messages.success(request,'Salvo com sucesso')
        return redirect('service_list')
    return render(request,'services/form.html',context(company,active='servicos',form=form,service=service,main_fields=[form[name] for name in form.fields if name not in fiscal_names],fiscal_fields=[form[name] for name in fiscal_names]))
