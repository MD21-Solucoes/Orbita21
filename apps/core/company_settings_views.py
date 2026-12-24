from pathlib import Path
from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods
from .models import Company
from .views import selected, context


class CompanyDetailsForm(forms.ModelForm):
    class Meta:
        model = Company
        fields = ['name', 'legal_name', 'tax_id', 'postal_code', 'address_line', 'street_number', 'complement', 'neighborhood', 'city', 'state', 'tax_regime', 'state_registration', 'municipal_registration', 'main_cnae']
        widgets = {'state': forms.TextInput(attrs={'maxlength': 2}), 'main_cnae': forms.TextInput(attrs={'placeholder': '0000-0/00'})}

    def clean_state(self):
        return self.cleaned_data['state'].strip().upper()


class CertificateForm(forms.Form):
    certificate = forms.FileField(label='Arquivo do certificado digital A1', widget=forms.FileInput(attrs={'accept': '.pfx,.p12'}))

    def clean_certificate(self):
        file = self.cleaned_data['certificate']
        if Path(file.name).suffix.lower() not in {'.pfx', '.p12'}:
            raise forms.ValidationError('Selecione um certificado A1 nos formatos .pfx ou .p12.')
        if not file.size or file.size > 5 * 1024 * 1024:
            raise forms.ValidationError('O arquivo deve ter conteúdo e no máximo 5 MB.')
        return file


@login_required
@require_http_methods(['GET', 'POST'])
def company_settings(request):
    company = selected(request)
    if not company:
        return redirect('companies')
    tab = 'certificate' if request.POST.get('action') == 'certificate' or request.GET.get('tab') == 'certificate' else 'details'
    details = CompanyDetailsForm(instance=company)
    certificate = CertificateForm()
    if request.method == 'POST':
        with transaction.atomic():
            company = Company.objects.select_for_update().get(pk=company.pk)
            if request.POST.get('action') == 'details':
                details = CompanyDetailsForm(request.POST, instance=company)
                if details.is_valid():
                    details.save()
                    messages.success(request, 'Dados da empresa salvos com sucesso.')
                    return redirect('settings_company')
            elif request.POST.get('action') == 'certificate':
                certificate = CertificateForm(request.POST, request.FILES)
                if certificate.is_valid():
                    previous = company.certificate.name
                    company.certificate = certificate.cleaned_data['certificate']
                    company.certificate_uploaded_at = timezone.now()
                    company.save(update_fields=['certificate', 'certificate_uploaded_at'])
                    if previous:
                        storage = company.certificate.storage
                        transaction.on_commit(lambda: storage.delete(previous))
                    messages.success(request, 'Certificado armazenado com sucesso. A configuração para emissão será feita em uma próxima etapa.')
                    return redirect('/configuracoes/minha-empresa/?tab=certificate')
            else:
                return render(request, 'settings/company.html', context(company, active='configuracoes', details_form=details, certificate_form=certificate, tab=tab), status=400)
    return render(request, 'settings/company.html', context(company, active='configuracoes', details_form=details, certificate_form=certificate, tab=tab))


@login_required
@require_GET
def taxes_home(request):
    company = selected(request)
    if not company:
        return redirect('companies')
    return render(request, 'settings/taxes.html', context(company, active='impostos'))
