from django import forms
from django.forms import BaseInlineFormSet, inlineformset_factory
from .models import Order, OrderItem, PaymentCondition


class OrderForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['payment_terms'].widget.attrs['list'] = 'payment-condition-options'

    class Meta:
        model = Order
        fields = ['customer_name', 'seller', 'project', 'payment_terms', 'status', 'freight_amount', 'freight_details', 'discount', 'additional_info', 'notes']
        widgets = {name: forms.Textarea(attrs={'rows': 4}) for name in ['freight_details', 'additional_info', 'notes']}


class ItemForm(forms.ModelForm):
    class Meta:
        model = OrderItem
        fields = ['description', 'quantity', 'unit_price']
        widgets = {'description': forms.TextInput(attrs={'placeholder': 'Descrição do item'}), 'quantity': forms.NumberInput(attrs={'step': '0.001', 'min': '0.001'}), 'unit_price': forms.NumberInput(attrs={'step': '0.01', 'min': '0'})}


class ItemFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()
        for form in self.forms:
            item = form.cleaned_data.get('id') if hasattr(form, 'cleaned_data') else None
            if item and not self.get_queryset().filter(pk=item.pk).exists():
                raise forms.ValidationError('Item inválido para este pedido e tipo.')


OrderItems = inlineformset_factory(Order, OrderItem, form=ItemForm, formset=ItemFormSet, extra=0, can_delete=True, max_num=200, validate_max=True)
