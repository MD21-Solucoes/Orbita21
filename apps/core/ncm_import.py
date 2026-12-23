from pathlib import Path
import unicodedata
from zipfile import ZipFile, BadZipFile
from openpyxl import load_workbook
from django.core.exceptions import ValidationError
from django.db import transaction
from .models import Company, FiscalCode
from .fiscal_formatting import format_ncm


class NCMImportError(ValueError):
    pass


def read_ncm_workbook(source):
    source=Path(source)
    if source.suffix.lower()!='.xlsx' or source.stat().st_size>10*1024*1024:
        raise NCMImportError('Use uma planilha .xlsx de até 10 MB.')
    try:
        with ZipFile(source) as archive:
            if sum(item.file_size for item in archive.infolist())>50*1024*1024:
                raise NCMImportError('A planilha excede o limite de conteúdo descompactado.')
        workbook=load_workbook(source,read_only=True,data_only=False,keep_links=False)
    except (BadZipFile,OSError,ValueError) as exc:
        raise NCMImportError(str(exc)) from exc
    try:
        sheet=workbook.worksheets[0]
        if (sheet.max_row or 0)>50001 or (sheet.max_column or 0)>100:
            raise NCMImportError('Use até 50.000 registros e 100 colunas.')
        rows=sheet.iter_rows()
        def label(value):
            return ''.join(char for char in unicodedata.normalize('NFKD',str(value or '')).lower() if char.isascii() and char.isalnum())
        headers=[label(cell.value) for cell in next(rows,())]
        indexes=[index for index,name in enumerate(headers) if name in ('codigo','codigoncm','ncm')]
        descriptions=[index for index,name in enumerate(headers) if name=='descricao']
        if len(indexes)!=1 or len(descriptions)!=1:
            raise NCMImportError('A planilha deve ter uma coluna Código e uma coluna Descrição.')
        records={}
        for index,cells in enumerate(rows,2):
            if not any(cell.value is not None for cell in cells):continue
            if any(cell.data_type=='f' for cell in cells):raise NCMImportError(f'Linha {index}: fórmulas não são aceitas.')
            try:
                value=cells[indexes[0]].value
                if not isinstance(value,str):raise NCMImportError(f'Linha {index}: informe o código como texto para preservar os zeros.')
                code=format_ncm(value)
                if not code:raise NCMImportError(f'Linha {index}: código vazio.')
            except ValidationError as exc:raise NCMImportError(f'Linha {index}: {exc.messages[0]}') from exc
            description=str(cells[descriptions[0]].value or '').strip()
            if code in records and records[code]!=description:
                raise NCMImportError(f'Linha {index}: código repetido com descrições diferentes.')
            records[code]=description
        if not records:raise NCMImportError('A planilha está vazia.')
        return records
    finally:
        workbook.close()


def import_ncm_workbook(source,company,*,dry_run=False):
    records=read_ncm_workbook(source)
    with transaction.atomic():
        Company.objects.select_for_update().get(pk=company.pk)
        existing=set()
        for code in FiscalCode.objects.filter(company=company,kind=FiscalCode.Kind.NCM).values_list('code',flat=True):
            try:existing.add(format_ncm(code))
            except ValidationError:continue
        new=[FiscalCode(company=company,kind=FiscalCode.Kind.NCM,code=code,description=description) for code,description in records.items() if code not in existing]
        if not dry_run:FiscalCode.objects.bulk_create(new,batch_size=500)
    return {'total':len(records),'created':len(new),'existing':len(records)-len(new)}
