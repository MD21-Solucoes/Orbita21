from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods
from django.http import Http404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from .forms import CompanyForm
from .models import Company

MODULES = [
    {'slug': 'clientes', 'name': 'Clientes', 'icon': '▦', 'tag': 'CADASTROS', 'description': 'Cadastro de clientes e contatos.', 'detail': ''},
    {'slug': 'pedidos', 'name': 'Pedidos', 'icon': '▤', 'tag': 'COMERCIAL', 'description': 'Cadastro e acompanhamento de pedidos.', 'detail': ''},
    {'slug': 'comercial', 'name': 'Gestão Comercial e emissão de NF-e', 'icon': '▤', 'tag': 'COMERCIAL E FISCAL', 'description': 'Organize os pedidos e acompanhe o caminho até a emissão da NF-e.', 'detail': 'Este módulo receberá os pedidos de venda e o fluxo de emissão de NF-e. A emissão fiscal será conectada ao provedor nas próximas etapas.'},
    {'slug': 'financeiro', 'name': 'Gestão financeira', 'icon': '↗', 'tag': 'MÓDULO FUTURO', 'description': 'Contas a pagar, contas a receber e fluxo de caixa em uma visão integrada.', 'detail': 'Módulo futuro para organizar os compromissos e recebimentos da empresa.'},
    {'slug': 'compras', 'name': 'Gestão de compras', 'icon': '▦', 'tag': 'MÓDULO FUTURO', 'description': 'Planeje suas compras e acompanhe os fornecedores.', 'detail': 'Módulo futuro para solicitações, pedidos de compra e acompanhamento de fornecedores.'},
    {'slug': 'estoque', 'name': 'Gestão de Estoque', 'icon': '▥', 'tag': 'MÓDULO FUTURO', 'description': 'Acompanhe produtos, movimentações e saldos de estoque.', 'detail': 'Módulo futuro para controlar entradas, saídas e a posição dos produtos em estoque.'},
    {'slug': 'visao-360', 'name': 'Visão 360°', 'icon': '◎', 'tag': 'VISÃO DA EMPRESA', 'description': 'Sua empresa no centro de tudo.', 'detail': 'A visão consolidada reunirá os pedidos, documentos fiscais, financeiro, compras e estoque conforme cada módulo for implementado.'},
    {'slug': 'notas-fiscais', 'name': 'Notas fiscais', 'icon': '▤', 'tag': 'FISCAL', 'description': 'Organize a emissão e acompanhe os documentos fiscais da sua empresa.', 'action': 'Emissão de notas', 'detail': 'O fluxo de emissão será conectado ao provedor fiscal, com configuração de certificado, série e regras tributárias.'},
    {'slug': 'contas-pagar', 'name': 'Contas a pagar', 'icon': '↗', 'tag': 'FINANCEIRO', 'description': 'Planeje pagamentos e mantenha os compromissos da empresa em dia.', 'action': 'Gerenciar pagamentos', 'detail': 'Aqui entrarão os lançamentos, vencimentos, fornecedores e a baixa de pagamentos.'},
    {'slug': 'contas-receber', 'name': 'Contas a receber', 'icon': '↙', 'tag': 'FINANCEIRO', 'description': 'Acompanhe recebimentos e tenha clareza sobre as próximas entradas.', 'action': 'Acompanhar recebimentos', 'detail': 'Aqui entrarão as cobranças, parcelas, clientes e a baixa de recebimentos.'},
    {'slug': 'fluxo-caixa', 'name': 'Fluxo de caixa', 'icon': '▥', 'tag': 'GESTÃO', 'description': 'Veja entradas e saídas para tomar decisões com mais segurança.', 'action': 'Ver fluxo de caixa', 'detail': 'A visão de caixa será calculada a partir dos lançamentos financeiros de cada empresa.'},
    {'slug': 'cadastros', 'name': 'Cadastros', 'icon': '▦', 'tag': 'BASE DO SISTEMA', 'description': 'Centralize clientes, fornecedores, produtos e serviços.', 'detail': 'Os cadastros serão compartilhados com os módulos financeiro e fiscal.'},
    {'slug': 'relatorios', 'name': 'Relatórios', 'icon': '◷', 'tag': 'GESTÃO', 'description': 'Transforme os números da sua operação em informação.', 'detail': 'Os relatórios serão disponibilizados conforme os módulos financeiros forem implementados.'},
    {'slug': 'configuracoes', 'name': 'Configurações', 'icon': '⚙', 'tag': 'SISTEMA', 'description': 'Prepare os parâmetros da empresa e as futuras integrações.', 'detail': 'Este espaço receberá os parâmetros fiscais, usuários, permissões e a conexão com o Task 21.'},
]


class AccountLoginView(LoginView):
    template_name = 'login.html'
    redirect_authenticated_user = True

    def form_valid(self, form):
        response = super().form_valid(form)
        self.request.session.set_expiry(1209600 if self.request.POST.get('remember_me') else 0)
        return response

def context(company, **kwargs):
    navigation = [item for item in MODULES if item['slug'] in {'comercial', 'financeiro', 'compras', 'estoque', 'visao-360', 'cadastros', 'relatorios', 'configuracoes'}]
    return {'company': company, 'modules': navigation, 'search_modules': MODULES, **kwargs}

def selected(request):
    return Company.objects.filter(pk=request.session.get('company_id')).first()

@login_required
@require_http_methods(['GET', 'POST'])
def companies(request):
    if request.method == 'POST':
        try:
            company_id = int(request.POST.get('company_id', ''))
        except (ValueError, TypeError):
            raise Http404
        company = get_object_or_404(Company, pk=company_id)
        request.session['company_id'] = company.pk
        return redirect('dashboard')
    return render(request, 'companies.html', {'companies': Company.objects.all()})

@login_required
@require_http_methods(['GET', 'POST'])
def company_create(request):
    form = CompanyForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        company = form.save()
        from .models import CustomerStatus
        CustomerStatus.objects.bulk_create([CustomerStatus(company=company,name=name) for name in ['Lead','Ativo','Inativo']])
        request.session['company_id'] = company.pk
        return redirect('dashboard')
    return render(request, 'company_form.html', {'form': form})

@login_required
def dashboard(request):
    company = selected(request)
    if not company:
        return redirect('companies')
    return render(request, 'dashboard.html', context(company, active='inicio'))

@login_required
def module(request, slug):
    company = selected(request)
    if not company:
        return redirect('companies')
    if slug == 'comercial':
        return redirect('order_kanban')
    if slug == 'pedidos':
        return redirect('order_list')
    if slug == 'configuracoes':
        return redirect('settings_home')
    if slug == 'clientes':
        return redirect('customer_list')
    item = next((item for item in MODULES if item['slug'] == slug), None)
    if item is None:
        raise Http404
    return render(request, 'module.html', context(company, active=slug, module=item))
