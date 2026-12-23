from pathlib import Path
import unicodedata
from zipfile import ZipFile, BadZipFile
from openpyxl import load_workbook
from django.core.exceptions import ValidationError
from django.db import transaction
from .models import Company, FiscalCode
from .fiscal_formatting import format_cest


class CESTImportError(ValueError):
    pass


def read_cest_workbook(source):
    source=Path(source)
    if source.suffix.lower()!='.xlsx' or source.stat().st_size>10*1024*1024:
        raise CESTImportError('Use uma planilha .xlsx de até 10 MB.')
    try:
        with ZipFile(source) as archive:
            if sum(item.file_size for item in archive.infolist())>50*1024*1024:
                raise CESTImportError('A planilha excede o limite de conteúdo descompactado.')
        workbook=load_workbook(source,read_only=True,data_only=False,keep_links=False)
    except (BadZipFile,OSError,ValueError) as exc:raise CESTImportError(str(exc)) from exc
    try:
        sheet=workbook.worksheets[0]
        if (sheet.max_row or 0)>50001 or (sheet.max_column or 0)>100:
            raise CESTImportError('Use até 50.000 registros e 100 colunas.')
        rows=sheet.iter_rows()
        def label(value):
            return ''.join(char for char in unicodedata.normalize('NFKD',str(value or '')).lower() if char.isascii() and char.isalnum())
        headers=[label(cell.value) for cell in next(rows,())]
        indexes=[i for i,name in enumerate(headers) if name in ('codigo','codigocest','cest')]
        descriptions=[i for i,name in enumerate(headers) if name=='descricao']
        ncm_indexes=[i for i,name in enumerate(headers) if name in ('ncmsh','ncm')]
        if len(indexes)!=1 or len(descriptions)!=1 or len(ncm_indexes)>1:
            raise CESTImportError('Use as colunas CEST e Descrição; NCM/SH é opcional.')
        records={}
        for index,cells in enumerate(rows,2):
            if not any(cell.value is not None for cell in cells):continue
            if any(cell.data_type=='f' for cell in cells):raise CESTImportError(f'Linha {index}: fórmulas não são aceitas.')
            value=cells[indexes[0]].value
            if not isinstance(value,str):raise CESTImportError(f'Linha {index}: informe o código CEST como texto.')
            try:code=format_cest(value)
            except ValidationError as exc:raise CESTImportError(f'Linha {index}: {exc.messages[0]}') from exc
            if not code:raise CESTImportError(f'Linha {index}: código vazio.')
            description=str(cells[descriptions[0]].value or '').strip()
            if code in records and records[code]['description']!=description:
                raise CESTImportError(f'Linha {index}: CEST repetido com descrições diferentes.')
            record=records.setdefault(code,{'description':description,'ncm_references':[]})
            if ncm_indexes:
                reference=cells[ncm_indexes[0]].value
                if reference is not None:
                    if isinstance(reference,float) and reference.is_integer():reference=int(reference)
                    reference=str(reference).strip()
                    if reference and reference not in record['ncm_references']:record['ncm_references'].append(reference)
        if not records:raise CESTImportError('A planilha está vazia.')
        return records
    finally:workbook.close()


def import_cest_workbook(source,company,*,dry_run=False):
    records=read_cest_workbook(source)
    with transaction.atomic():
        Company.objects.select_for_update().get(pk=company.pk)
        existing={}
        for item in FiscalCode.objects.filter(company=company,kind=FiscalCode.Kind.CEST):
            try:existing.setdefault(format_cest(item.code),item)
            except ValidationError:continue
        new=[];updated=[]
        for code,record in records.items():
            if code not in existing:
                new.append(FiscalCode(company=company,kind=FiscalCode.Kind.CEST,code=code,**record))
            else:
                item=existing[code]
                references=list(item.ncm_references)
                for reference in record['ncm_references']:
                    if reference not in references:references.append(reference)
                if references!=item.ncm_references:
                    item.ncm_references=references;updated.append(item)
        if not dry_run:
            FiscalCode.objects.bulk_create(new,batch_size=500)
            if updated:FiscalCode.objects.bulk_update(updated,['ncm_references'])
    return {'total':len(records),'created':len(new),'existing':len(records)-len(new),'updated_references':len(updated),'references':sum(len(record['ncm_references']) for record in records.values())}
