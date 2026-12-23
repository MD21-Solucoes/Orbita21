from django import forms
from .models import OrderKanbanColumn

class ColumnForm(forms.ModelForm):
    score = forms.IntegerField(label='Pontuação', min_value=0, max_value=2147483647, initial=0, required=False)
    class Meta:
        model=OrderKanbanColumn
        fields=['name','score','position']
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
        if any(existing.casefold() == name.casefold() for existing in OrderKanbanColumn.objects.filter(company=self.company).exclude(pk=self.instance.pk).values_list('name', flat=True)):
            raise forms.ValidationError('Já existe uma coluna com este nome nesta empresa.')
        return name
    def clean_position(self):
        position=self.cleaned_data['position']
        if not 1<=position<=self.limit:
            raise forms.ValidationError(f'Informe uma posição entre 1 e {self.limit}.')
        return position

    def clean_score(self):
        return self.cleaned_data.get('score') or 0
    def clean(self):
        data=super().clean()
        if not self.instance.pk and OrderKanbanColumn.objects.filter(company=self.company).count() >= 10:
            raise forms.ValidationError('Limite de 10 colunas por empresa. Edite uma coluna existente.')
        return data
