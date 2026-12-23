import re
from django.core.exceptions import ValidationError


def format_ncm(value):
    code=str(value or '').strip()
    if not code:return ''
    if not re.fullmatch(r'[0-9]{8}|[0-9]{4}\.[0-9]{2}\.[0-9]{2}',code):
        raise ValidationError('Informe o NCM com 8 dígitos, no formato 0000.00.00.')
    digits=code.replace('.','')
    return f'{digits[:4]}.{digits[4:6]}.{digits[6:]}'
