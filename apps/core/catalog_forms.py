from django import forms
from .fiscal_formatting import format_ncm, format_cest
from django.core.exceptions import ValidationError
from .catalog_choices import SPED_ITEM_CHOICES, MERCHANDISE_ORIGIN_CHOICES
from .models import Product, Service
from django.core.files.uploadedfile import UploadedFile


class ProductImageInput(forms.ClearableFileInput):
    template_name = 'products/image_input.html'


class ProductForm(forms.ModelForm):
    sped_item = forms.ChoiceField(label='Item do SPED', required=False, choices=[('', 'Selecione...')] + SPED_ITEM_CHOICES)
    merchandise_origin = forms.ChoiceField(label='Origem da mercadoria', required=False, choices=[('', 'Selecione...')] + MERCHANDISE_ORIGIN_CHOICES)

    class Meta:
        model = Product
        fields = ['image', 'sku', 'name', 'unit', 'unit_price', 'category', 'description', 'ncm', 'sped_item', 'merchandise_origin', 'cest', 'ean_gtin']
        labels = {'image': 'Foto do produto', 'sku': 'Código do produto', 'name': 'Descrição', 'unit': 'Unidade de medida', 'unit_price': 'Valor', 'category': 'Família de produto', 'description': 'Características do produto', 'ncm': 'NCM', 'sped_item': 'Item do SPED', 'merchandise_origin': 'Origem da mercadoria', 'cest': 'CEST', 'ean_gtin': 'EAN / GTIN'}
        widgets = {'image': ProductImageInput(), 'description': forms.Textarea(attrs={'rows': 5})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ('sped_item','merchandise_origin'):
            current=getattr(self.instance,name,'')
            field=self.fields[name]
            if self.instance.pk and current and current not in dict(field.choices):
                field.choices=list(field.choices)+[(current,f'Valor anterior: {current}')]
        for name, field in self.fields.items():
            field.widget.attrs['class'] = 'form-control'
            if name in Product.UPPERCASE_FIELDS and not isinstance(field.widget, forms.Select):
                field.widget.attrs.update({'data-product-uppercase': 'true', 'autocapitalize': 'characters'})
            if name in ('sku', 'name', 'unit', 'unit_price'):
                field.required = True
        self.fields['ncm'].widget.attrs.update({'data-ncm-mask':'true','placeholder':'0000.00.00','inputmode':'numeric','maxlength':10,'pattern':r'[0-9]{4}\.[0-9]{2}\.[0-9]{2}'})
        try:self.initial['ncm']=format_ncm(self.initial.get('ncm',''))
        except ValidationError:pass
        self.fields['cest'].widget.attrs.update({'data-cest-mask':'true','placeholder':'00.000.00','inputmode':'numeric','maxlength':9,'pattern':r'[0-9]{2}\.[0-9]{3}\.[0-9]{2}'})
        try:self.initial['cest']=format_cest(self.initial.get('cest',''))
        except ValidationError:pass
        self.fields['unit_price'].widget.attrs['min'] = '0'

    def clean(self):
        cleaned = super().clean()
        for name in Product.UPPERCASE_FIELDS:
            if name in cleaned:
                cleaned[name] = cleaned[name].upper()
        return cleaned

    def clean_ncm(self):
        return format_ncm(self.cleaned_data.get("ncm"))

    def clean_cest(self):
        return format_cest(self.cleaned_data.get("cest"))

    def clean_unit_price(self):
        value = self.cleaned_data['unit_price']
        if value < 0:
            raise forms.ValidationError('O valor não pode ser negativo.')
        return value

    def clean_image(self):
        image=self.cleaned_data.get('image')
        if isinstance(image, UploadedFile):
            if image.size > 5 * 1024 * 1024:
                raise forms.ValidationError('Use uma foto de até 5 MB.')
            extensions={'JPEG':'.jpg','PNG':'.png','WEBP':'.webp'}
            extension=extensions.get(image.image.format)
            if not extension:
                raise forms.ValidationError('Use uma imagem PNG, JPEG ou WEBP.')
            image.name='photo'+extension
        return image


class ServiceForm(forms.ModelForm):
    class Meta:
        model = Service
        fields = ['code', 'name', 'base_price', 'category', 'description', 'nbs_code', 'taxation_type', 'municipal_service_code', 'iss_rate']
        labels = {'code': 'Código do serviço', 'name': 'Descrição', 'base_price': 'Valor', 'category': 'Família do serviço', 'description': 'Características do serviço', 'nbs_code': 'Código NBS', 'taxation_type': 'Tipo de tributação', 'municipal_service_code': 'Código do serviço no município', 'iss_rate': 'Alíquota de ISS (%)'}
        widgets = {'description': forms.Textarea(attrs={'rows': 5})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            field.widget.attrs['class'] = 'form-control'
            if name in Service.UPPERCASE_FIELDS:
                field.widget.attrs.update({'data-service-uppercase': 'true', 'autocapitalize': 'characters'})
            if name in ('code', 'name', 'base_price'):
                field.required = True
        self.fields['base_price'].widget.attrs['min'] = '0'
        self.fields['iss_rate'].widget.attrs.update({'min': '0', 'max': '100', 'step': '0.01'})

    def clean(self):
        cleaned = super().clean()
        for name in Service.UPPERCASE_FIELDS:
            if name in cleaned:
                cleaned[name] = cleaned[name].upper()
        return cleaned

    def clean_base_price(self):
        value = self.cleaned_data['base_price']
        if value < 0:
            raise forms.ValidationError('O valor não pode ser negativo.')
        return value

    def clean_iss_rate(self):
        value = self.cleaned_data['iss_rate']
        if value is not None and not 0 <= value <= 100:
            raise forms.ValidationError('Informe um percentual entre 0 e 100.')
        return value
