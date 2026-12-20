from django import forms
from .models import Company


class CompanyForm(forms.ModelForm):
    class Meta:
        model = Company
        fields = ['name', 'legal_name', 'tax_id']
        widgets = {'name': forms.TextInput(attrs={'placeholder': 'Como sua empresa é conhecida', 'autofocus': True}), 'legal_name': forms.TextInput(attrs={'placeholder': 'Nome empresarial'}), 'tax_id': forms.TextInput(attrs={'placeholder': 'Opcional nesta etapa'})}
