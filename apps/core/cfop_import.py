from pathlib import Path
import unicodedata
from zipfile import ZipFile, BadZipFile
from openpyxl import load_workbook
from django.core.exceptions import ValidationError
from django.db import transaction
from .models import Company, FiscalCode
from .fiscal_formatting import format_cfop


class CFOPImportError(ValueError):
    pass


def read_cfop_workbook(source):
    source=Path(source)
    if source.suffix.lower()!='.xlsx' or source.stat().st_size>10*1024*1024:
        raise CFOPImportError('Use uma planilha .xlsx de até 10 MB.')
    try:
        with ZipFile(source) as archive:
            if sum(item.file_size for item in archive.infolist())>50*1024*1024:
                raise CFOPImportError('A planilha excede o limite de conteúdo descompactado.')
        workbook=load_workbook(source,read_only=True,data_only=False,keep_links=False)
    except (BadZipFile,OSError,ValueError) as exc:
        raise CFOPImportError(str(exc)) from exc
    try:
        sheet=workbook.worksheets[0]
        if (sheet.max_row or 0)>50001 or (sheet.max_column or 0)>100:
            raise CFOPImportError('Use até 50.000 registros e 100 colunas.')
        rows=sheet.iter_rows()
        def label(value):
            return ''.join(char for char in unicodedata.normalize('NFKD',str(value or '')).lower() if char.isascii() and char.isalnum())
        headers=[label(cell.value) for cell in next(rows,())]
        indexes=[index for index,name in enumerate(headers) if name in ('codigo','codigocfop','cfop')]
        descriptions=[index for index,name in enumerate(headers) if name in ('descricao','descricaocfop')]
        if len(indexes)!=1 or len(descriptions)!=1:
            raise CFOPImportError('A planilha deve ter uma coluna Código e uma coluna Descrição.')
        records={}
        for index,cells in enumerate(rows,2):
            if not any(cell.value is not None for cell in cells):continue
            if any(cell.data_type=='f' for cell in cells):raise CFOPImportError(f'Linha {index}: fórmulas não são aceitas.')
            try:
                value=cells[indexes[0]].value
                if isinstance(value,float) and value.is_integer():value=int(value)
                if isinstance(value,bool) or not isinstance(value,(str,int)):
                    raise CFOPImportError(f'Linha {index}: código CFOP inválido.')
                code=format_cfop(value)
                if not code:raise CFOPImportError(f'Linha {index}: código vazio.')
            except ValidationError as exc:raise CFOPImportError(f'Linha {index}: {exc.messages[0]}') from exc
            description=str(cells[descriptions[0]].value or '').strip()
            if code in records and records[code]!=description:
                raise CFOPImportError(f'Linha {index}: código repetido com descrições diferentes.')
            records[code]=description
        if not records:raise CFOPImportError('A planilha está vazia.')
        return records
    finally:
        workbook.close()


def import_cfop_workbook(source,company,*,dry_run=False):
    records=read_cfop_workbook(source)
    with transaction.atomic():
        Company.objects.select_for_update().get(pk=company.pk)
        existing=set()
        for code in FiscalCode.objects.filter(company=company,kind=FiscalCode.Kind.CFOP).values_list('code',flat=True):
            try:existing.add(format_cfop(code))
            except ValidationError:continue
        new=[FiscalCode(company=company,kind=FiscalCode.Kind.CFOP,code=code,description=description) for code,description in records.items() if code not in existing]
        if not dry_run:FiscalCode.objects.bulk_create(new,batch_size=500)
    return {'total':len(records),'created':len(new),'existing':len(records)-len(new)}
