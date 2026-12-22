from django import forms
from .models import OrderKanbanColumn

class ColumnForm(forms.ModelForm):
    class Meta:
        model=OrderKanbanColumn
        fields=['name','position']
    def __init__(self,*args,company,**kwargs):
        super().__init__(*args,**kwargs)
        self.company=company
        self.instance.company=company
        self.limit=OrderKanbanColumn.objects.filter(company=company).exclude(pk=self.instance.pk).count()+1
        self.fields['position'].min_value=1
        self.fields['position'].widget.attrs.update({'min':1,'max':self.limit})
        if not self.instance.pk:
            self.initial['position']=self.limit
    def clean_name(self):
        name=self.cleaned_data['name'].strip()
        if OrderKanbanColumn.objects.filter(company=self.company,name__iexact=name).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('Já existe uma coluna com este nome nesta empresa.')
        return name
    def clean_position(self):
        position=self.cleaned_data['position']
        if not 1<=position<=self.limit:
            raise forms.ValidationError(f'Informe uma posição entre 1 e {self.limit}.')
        return position
