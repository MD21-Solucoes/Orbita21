import json
import re
from urllib.error import URLError
from urllib.request import Request, urlopen
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from .views import selected


@login_required
@require_POST
def lookup(request):
    company = selected(request)
    if not company:
        return JsonResponse({'error': 'Selecione uma empresa.'}, status=400)
    kind = request.POST.get('kind')
    throttle = f'customer-lookup:{request.user.pk}'
    if not cache.add(throttle, True, 2):
        return JsonResponse({'error': 'Aguarde alguns segundos antes de consultar novamente.'}, status=429)
    document = re.sub(r'\D', '', request.POST.get('tax_id', ''))
    if kind != 'cnpj' or len(document) != 14:
        return JsonResponse({'error': 'A consulta automática está disponível para CNPJ numérico com 14 dígitos.'}, status=400)
    key = 'cnpj:v2:' + document
    result = cache.get(key)
    if result is None:
        try:
            req = Request('https://brasilapi.com.br/api/cnpj/v1/' + document, headers={'User-Agent': 'Orbita21/0.1', 'Accept': 'application/json'})
            with urlopen(req, timeout=10) as response:
                data = json.loads(response.read(1024 * 1024))
            result = {target: str(data.get(source) or '') for target, source in {'name': 'razao_social', 'trading_name': 'nome_fantasia', 'phone': 'ddd_telefone_1', 'email': 'email', 'postal_code': 'cep', 'address_line': 'logradouro', 'street_number': 'numero', 'complement': 'complemento', 'neighborhood': 'bairro', 'city': 'municipio', 'state': 'uf'}.items()}
            result['main_cnae'] = str(data.get('cnae_fiscal') or '')
            cache.set(key, result, 86400)
        except (URLError, TimeoutError, ValueError, OSError, TypeError, AttributeError):
            return JsonResponse({'error': 'Não foi possível consultar este CNPJ agora. Confira o número ou preencha os dados manualmente.'}, status=502)
    return JsonResponse(result)
