from decimal import Decimal
from io import BytesIO
from tempfile import TemporaryDirectory
from PIL import Image
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, Client, override_settings
from django.urls import reverse
from .models import Company, Product, Service


class CatalogTests(TestCase):
    def setUp(self):
        self.user=get_user_model().objects.create_user(username='catalog-user')
        self.client.force_login(self.user)
        self.company=Company.objects.create(name='A')
        self.other=Company.objects.create(name='B')
        self.client.post('/',{'company_id':self.company.pk})
        self.media=TemporaryDirectory()
        self.override=override_settings(MEDIA_ROOT=self.media.name)
        self.override.enable()
        self.addCleanup(self.media.cleanup)
        self.addCleanup(self.override.disable)
    def product_data(self,**changes):
        data={'sku':'p001','name':'motor elétrico','unit':'un','unit_price':'123.45','category':'industrial','description':'modelo teste','ncm':'00123456','sped_item':'01','merchandise_origin':'0','cest':'0123456','ean_gtin':'0123456789012'}
        data.update(changes);return data
    def service_data(self,**changes):
        data={'code':'s001','name':'instalação','base_price':'200.50','category':'manutenção','description':'serviço teste','nbs_code':'001234','taxation_type':'normal','municipal_service_code':'0001','iss_rate':'5.25'}
        data.update(changes);return data
    def photo(self):
        buffer=BytesIO();Image.new('RGB',(20,20),'gold').save(buffer,'PNG')
        return SimpleUploadedFile('foto.png',buffer.getvalue(),content_type='image/png')
    def test_product_fields_uppercase_search_and_edit(self):
        page=self.client.get(reverse('product_create'))
        self.assertContains(page,'Tributos e Outras características')
        self.assertContains(page,'product-delete-photo')
        self.assertRedirects(self.client.post(reverse('product_create'),self.product_data()),reverse('product_list'))
        product=Product.objects.get()
        self.assertEqual(product.company,self.company)
        self.assertEqual(product.name,'MOTOR ELÉTRICO')
        self.assertEqual(product.unit_price,Decimal('123.45'))
        self.assertEqual(product.ncm,'0012.34.56')
        self.assertContains(self.client.get(reverse('product_list'),{'q':'P001'}),product.name)
        self.assertContains(self.client.get(reverse('product_list'),{'q':'industrial'}),product.name)
        self.client.post(reverse('product_edit',args=[product.pk]),self.product_data(name='alterado'))
        product.refresh_from_db();self.assertEqual(product.name,'ALTERADO')
    def test_service_fields_validation_and_edit(self):
        self.assertContains(self.client.get(reverse('service_create')),'Alíquota de ISS')
        self.assertRedirects(self.client.post(reverse('service_create'),self.service_data()),reverse('service_list'))
        service=Service.objects.get()
        self.assertEqual(service.name,'INSTALAÇÃO')
        self.assertEqual(service.municipal_service_code,'0001')
        self.assertEqual(service.iss_rate,Decimal('5.25'))
        for change in [{'iss_rate':'-1'},{'iss_rate':'100.01'},{'base_price':'-1'},{'code':''},{'name':''}]:
            self.assertEqual(self.client.post(reverse('service_create'),self.service_data(**change)).status_code,200)
        self.assertEqual(Service.objects.count(),1)
        self.client.post(reverse('service_edit',args=[service.pk]),self.service_data(name='suporte',iss_rate='0'))
        service.refresh_from_db();self.assertEqual(service.name,'SUPORTE');self.assertEqual(service.iss_rate,0)
    def test_photo_upload_display_preserve_clear_and_foreign_scope(self):
        self.client.post(reverse('product_create'),self.product_data(image=self.photo()))
        product=Product.objects.get()
        original=product.image.name
        self.assertTrue(original.startswith(f'products/{self.company.pk}/'))
        response=self.client.get(reverse('product_image',args=[product.pk]))
        self.assertEqual(response.status_code,200);self.assertEqual(response['Content-Type'],'image/png')
        self.assertTrue(b''.join(response.streaming_content))
        self.client.post(reverse('product_edit',args=[product.pk]),self.product_data())
        product.refresh_from_db();self.assertEqual(product.image.name,original)
        self.client.post('/',{'company_id':self.other.pk})
        self.assertEqual(self.client.get(reverse('product_image',args=[product.pk])).status_code,404)
        self.client.post('/',{'company_id':self.company.pk})
        self.client.post(reverse('product_edit',args=[product.pk]),self.product_data(**{'image-clear':'on'}))
        product.refresh_from_db();self.assertFalse(product.image)
        self.assertEqual(self.client.get(reverse('product_image',args=[product.pk])).status_code,404)
    def test_product_invalid_values_and_file_are_not_saved(self):
        for change in [{'sku':''},{'unit':''},{'name':''},{'unit_price':'-0.01'},{'image':SimpleUploadedFile('bad.png',b'not an image',content_type='image/png')}]:
            self.assertEqual(self.client.post(reverse('product_create'),self.product_data(**change)).status_code,200)
            self.assertEqual(Product.objects.count(),0)
    def test_scope_csrf_and_pagination(self):
        foreign_product=Product.objects.create(company=self.other,sku='OTHER',name='EXCLUSIVO')
        foreign_service=Service.objects.create(company=self.other,code='OTHER',name='EXCLUSIVO')
        for route,item,data in [('product_edit',foreign_product,self.product_data()),('service_edit',foreign_service,self.service_data())]:
            self.assertEqual(self.client.get(reverse(route,args=[item.pk])).status_code,404)
            self.assertEqual(self.client.post(reverse(route,args=[item.pk]),data).status_code,404)
        self.assertNotContains(self.client.get(reverse('product_list')),'EXCLUSIVO')
        self.assertNotContains(self.client.get(reverse('service_list')),'EXCLUSIVO')
        Product.objects.bulk_create([Product(company=self.company,name=f'PRODUTO {i:02}',sku=str(i)) for i in range(31)])
        page=self.client.get(reverse('product_list'))
        self.assertEqual(len(page.context['page_obj']),30)
        self.assertEqual(len(self.client.get(reverse('product_list'),{'page':2}).context['page_obj']),1)
        csrf=Client(enforce_csrf_checks=True);csrf.force_login(self.user)
        session=csrf.session;session['company_id']=self.company.pk;session.save()
        self.assertEqual(csrf.post(reverse('product_create'),self.product_data()).status_code,403)
        self.client.logout()
        self.assertEqual(self.client.get(reverse('service_list')).status_code,302)

    def test_fiscal_selects_validate_codes_and_preserve_legacy_values(self):
        from .catalog_forms import ProductForm
        form=ProductForm()
        self.assertEqual(form.fields['sped_item'].widget.input_type,'select')
        self.assertEqual(form.fields['merchandise_origin'].widget.input_type,'select')
        self.assertEqual(len(form.fields['sped_item'].choices),13)
        self.assertEqual(len(form.fields['merchandise_origin'].choices),10)
        self.assertNotIn('data-product-uppercase',form.fields['sped_item'].widget.attrs)
        for codes in [('00','0'),('99','8')]:
            response=self.client.post(reverse('product_create'),self.product_data(sped_item=codes[0],merchandise_origin=codes[1]))
            self.assertRedirects(response,reverse('product_list'))
            saved=Product.objects.order_by('-pk').first()
            self.assertEqual((saved.sped_item,saved.merchandise_origin),codes)
        for changes in [{'sped_item':'11'},{'merchandise_origin':'9'},{'merchandise_origin':'NACIONAL'}]:
            self.assertEqual(self.client.post(reverse('product_create'),self.product_data(**changes)).status_code,200)
        self.assertEqual(Product.objects.count(),2)
        legacy=Product.objects.create(company=self.company,name='ANTIGO',sku='OLD',unit='UN',sped_item='VALOR ANTIGO',merchandise_origin='NACIONAL')
        data=self.product_data(sped_item='VALOR ANTIGO',merchandise_origin='NACIONAL')
        self.assertRedirects(self.client.post(reverse('product_edit',args=[legacy.pk]),data),reverse('product_list'))
        legacy.refresh_from_db()
        self.assertEqual(legacy.sped_item,'VALOR ANTIGO')
        self.assertEqual(legacy.merchandise_origin,'NACIONAL')

    def test_ncm_mask_is_applied_on_save_and_existing_product_display(self):
        from .catalog_forms import ProductForm
        response=self.client.post(reverse('product_create'),self.product_data(ncm='01012100'))
        self.assertRedirects(response,reverse('product_list'))
        product=Product.objects.get()
        self.assertEqual(product.ncm,'0101.21.00')
        self.assertEqual(ProductForm(instance=product).fields['ncm'].max_length,10)
        response=self.client.post(reverse('product_edit',args=[product.pk]),self.product_data(ncm='123'))
        self.assertEqual(response.status_code,200)
        product.refresh_from_db();self.assertEqual(product.ncm,'0101.21.00')

    def test_cest_mask_on_product_save_and_validation(self):
        from .catalog_forms import ProductForm
        self.assertRedirects(self.client.post(reverse('product_create'),self.product_data(cest='0100100')),reverse('product_list'))
        product=Product.objects.get();self.assertEqual(product.cest,'01.001.00')
        self.assertEqual(ProductForm(instance=product).fields['cest'].max_length,9)
        self.assertEqual(self.client.post(reverse('product_edit',args=[product.pk]),self.product_data(cest='123')).status_code,200)
        product.refresh_from_db();self.assertEqual(product.cest,'01.001.00')
