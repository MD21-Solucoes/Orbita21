from io import BytesIO
import unicodedata
import re
from zipfile import ZipFile, BadZipFile
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import FileResponse
from django.shortcuts import render, redirect
from django.views.decorators.http import require_http_methods
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils.exceptions import InvalidFileException
from .customer_forms import CustomerForm, ContactForm
from .views import context, selected


COLUMNS = [(name, label) for name, label in [
    ('suggested_name', 'Nome sugerido'), ('name', 'Razão social / Nome'), ('trading_name', 'Nome fantasia'), ('customer_type', 'Tipo de pessoa'), ('tax_id', 'CNPJ/CPF'), ('phone', 'Telefone'), ('whatsapp', 'WhatsApp'), ('email', 'E-mail'), ('website', 'Site'), ('segment', 'Segmento'), ('salesperson', 'Vendedor responsável'), ('status', 'Status'), ('group', 'Grupo'), ('tags', 'Tags'), ('postal_code', 'CEP'), ('address_line', 'Endereço'), ('street_number', 'Número'), ('complement', 'Complemento'), ('neighborhood', 'Bairro'), ('city', 'Cidade'), ('state', 'Estado'), ('notes', 'Observações'), ('state_registration','Inscrição estadual'), ('municipal_registration','Inscrição municipal'), ('suframa_registration','Inscrição SUFRAMA'), ('tax_contributor','Contribuinte do ICMS'), ('fiscal_notes','Observações fiscais para a NF-e'), ('fiscal_notes_on_invoice','Incluir observações fiscais na NF-e')]]
CONTACT_COLUMNS = [(name, 'Contato - ' + label) for name, label in [('name', 'Nome'), ('role', 'Cargo'), ('email', 'E-mail'), ('phone', 'Telefone'), ('whatsapp', 'WhatsApp'), ('is_primary', 'Principal'), ('notes', 'Observações')]]


def key(value):
    return re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD', str(value or '').lower()).encode('ascii', 'ignore').decode())


def text(value):
    if value is None:
        return ''
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


class ImportErrorDetail(Exception):
    pass


def import_customers(upload, company):
    if not upload.name.lower().endswith('.xlsx') or upload.size > 5 * 1024 * 1024:
        raise ImportErrorDetail('Envie uma planilha .xlsx de até 5 MB.')
    raw = upload.read()
    try:
        with ZipFile(BytesIO(raw)) as archive:
            if sum(info.file_size for info in archive.infolist()) > 30 * 1024 * 1024:
                raise ImportErrorDetail('A planilha excede o limite de conteúdo descompactado.')
        workbook = load_workbook(BytesIO(raw), read_only=True, data_only=False)
    except (BadZipFile, InvalidFileException, ValueError, OSError, KeyError):
        raise ImportErrorDetail('Não foi possível ler a planilha. Baixe e preencha o modelo.') from None
    try:
        if 'Clientes' not in workbook.sheetnames:
            raise ImportErrorDetail('A planilha precisa conter a aba Clientes.')
        sheet = workbook['Clientes']
        if (sheet.max_row or 0) > 1001 or (sheet.max_column or 0) > 100:
            raise ImportErrorDetail('Importe até 1.000 clientes por planilha, com até 100 colunas.')
        rows = sheet.iter_rows(max_col=100, max_row=min(sheet.max_row or 1, 1001))
        headers = [key(cell.value) for cell in next(rows, ())]
        nonempty = [header for header in headers if header]
        if len(nonempty) != len(set(nonempty)):
            raise ImportErrorDetail('Há títulos de colunas repetidos.')
        if key('Razão social / Nome') not in headers:
            raise ImportErrorDetail('Falta a coluna Razão social / Nome.')
        mapping = {key(label): (field, False) for field, label in COLUMNS}
        mapping.update({key(label): (field, True) for field, label in CONTACT_COLUMNS})
        count = 0
        with transaction.atomic():
            for index, row in enumerate(rows, 2):
                if not any(cell.value is not None and str(cell.value).strip() for cell in row):
                    continue
                if any(cell.data_type == 'f' for cell in row):
                    raise ImportErrorDetail(f'Linha {index}: fórmulas não são aceitas. Cole os valores como texto.')
                data, contact_data = {}, {}
                for header, cell in zip(headers, row):
                    if header in mapping:
                        field, contact = mapping[header]
                        (contact_data if contact else data)[field] = text(cell.value)
                data['customer_type'] = 'person' if key(data.get('customer_type', '')) in {'person', 'pessoafisica', 'pf'} else 'company'
                data['status'] = {'ativo': 'Ativo', 'active': 'Ativo', 'inativo': 'Inativo', 'inactive': 'Inativo', 'lead': 'Lead', '': 'Ativo'}.get(key(data.get('status', '')), data.get('status'))
                if 'tax_contributor' in data:
                    data['tax_contributor'] = {'contribuinte':'contributor','naocontribuinte':'non_contributor'}.get(key(data['tax_contributor']),data['tax_contributor'])
                if 'fiscal_notes_on_invoice' in data:
                    data['fiscal_notes_on_invoice'] = key(data['fiscal_notes_on_invoice']) in {'sim','true','1','yes'}
                form = CustomerForm(data, company=company)
                contact_data['is_primary'] = key(contact_data.get('is_primary')) in {'sim', 'true', '1', 'yes'}
                has_contact = any(v for k, v in contact_data.items() if k != 'is_primary')
                contact = ContactForm(contact_data) if has_contact else None
                valid = form.is_valid()
                if contact:
                    valid = contact.is_valid() and valid
                if not valid:
                    error_text = '; '.join(f'{field}: {", ".join(errors)}' for source in [form, contact] if source is not None for field, errors in source.errors.items())
                    raise ImportErrorDetail(f'Linha {index}: {error_text}')
                customer = form.save()
                if contact:
                    obj = contact.save(commit=False)
                    obj.customer = customer
                    obj.save()
                count += 1
            if count == 0:
                raise ImportErrorDetail('A planilha está vazia. Preencha ao menos um cliente.')
        return count
    finally:
        workbook.close()


@login_required
@require_http_methods(['GET', 'POST'])
def customer_import(request):
    company = selected(request)
    if not company:
        return redirect('companies')
    error = ''
    if request.method == 'POST':
        upload = request.FILES.get('spreadsheet')
        if not upload:
            error = 'Selecione a planilha .xlsx para importar.'
        else:
            try:
                count = import_customers(upload, company)
                messages.success(request, f'{count} cliente(s) importado(s) com sucesso.')
                return redirect('customer_list')
            except ImportErrorDetail as exc:
                error = str(exc)
    return render(request, 'customers/import.html', context(company, active='clientes', error=error))


@login_required
@require_http_methods(['GET'])
def customer_template(request):
    if not selected(request):
        return redirect('companies')
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = 'Clientes'
    sheet.append([label for _, label in COLUMNS + CONTACT_COLUMNS])
    sheet.freeze_panes = 'A2'
    sheet.auto_filter.ref = sheet.dimensions
    for cell in sheet[1]:
        cell.font = Font(bold=True, color='FFFFFF')
        cell.fill = PatternFill('solid', fgColor='102C4D')
        sheet.column_dimensions[cell.column_letter].width = 24
    for column in ['E', 'R']:
        for row in range(2, 1002):
            sheet[f'{column}{row}'].number_format = '@'
    output = BytesIO()
    workbook.save(output)
    workbook.close()
    output.seek(0)
    return FileResponse(output, as_attachment=True, filename='modelo_clientes_orbita21.xlsx')
