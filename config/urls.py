from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from apps.core import views
from django.contrib.auth.views import LogoutView
from apps.core import order_views, kanban_views, group_views, registration_views, proposal_settings_views, catalog_views, fiscal_views
from apps.core import customer_views, customer_lookups
from apps.core import customer_import, company_settings_views, tax_rule_views, simple_tax_views

from md21_bridge import views as md21_views

urlpatterns = [
    path('impostos/consulta/<str:kind>/', tax_rule_views.target_lookup, name='tax_rule_target_lookup'),
    path('impostos/', tax_rule_views.rule_list, name='tax_rule_list'),
    path('impostos/nova/', simple_tax_views.rule_setup, name='simple_tax_rule_create'),
    path('impostos/calculo-anterior/novo/', tax_rule_views.rule_edit, name='tax_rule_create'),
    path('impostos/<int:pk>/', simple_tax_views.rule_overview, name='simple_tax_rule_overview'),
    path('impostos/<int:pk>/dados/', simple_tax_views.rule_setup, name='simple_tax_rule_setup'),
    path('impostos/<int:pk>/tributos/<str:kind>/', simple_tax_views.component_edit, name='simple_tax_component'),
    path('impostos/<int:pk>/calculo-anterior/', tax_rule_views.rule_edit, name='tax_rule_edit'),
    path('impostos/<int:pk>/duplicar/', tax_rule_views.rule_duplicate, name='tax_rule_duplicate'),
    path('impostos/<int:pk>/inativar/', tax_rule_views.rule_deactivate, name='tax_rule_deactivate'),
    path('impostos/', tax_rule_views.rule_list, name='taxes_home'),
    path('configuracoes/regras-de-impostos/', tax_rule_views.legacy_redirect),
    path('configuracoes/regras-de-impostos/<path:legacy_path>', tax_rule_views.legacy_redirect),
    path('configuracoes/minha-empresa/', company_settings_views.company_settings, name='settings_company'),
    path('produtos/', catalog_views.product_list, name='product_list'),
    path('produtos/novo/', catalog_views.product_form, name='product_create'),
    path('produtos/<int:pk>/', catalog_views.product_form, name='product_edit'),
    path('produtos/<int:pk>/foto/', catalog_views.product_image, name='product_image'),
    path('servicos/', catalog_views.service_list, name='service_list'),
    path('servicos/novo/', catalog_views.service_form, name='service_create'),
    path('servicos/<int:pk>/', catalog_views.service_form, name='service_edit'),
    path('md21/entrar/', md21_views.enter, name='md21_enter'),
    path('md21/', md21_views.portal, name='md21_portal'),
    path('clientes/importar/', customer_import.customer_import, name='customer_import'),
    path('clientes/modelo/', customer_import.customer_template, name='customer_template'),
    path('clientes/', customer_views.customer_list, name='customer_list'),
    path('clientes/novo/', customer_views.customer_edit, name='customer_create'),
    path('clientes/consulta/', customer_lookups.lookup, name='customer_lookup'),
    path('clientes/excluir/', customer_views.customer_delete, name='customer_bulk_delete'),
    path('clientes/<int:pk>/', customer_views.customer_edit, name='customer_edit'),
    path('clientes/<int:pk>/visao-360/', customer_views.customer_detail, name='customer_detail'),
    path('clientes/<int:pk>/excluir/', customer_views.customer_delete, name='customer_delete'),
    path('configuracoes/parametros-fiscais/', fiscal_views.fiscal_home, name='settings_fiscal_home'),
    path('configuracoes/parametros-fiscais/<str:kind>/consulta/', fiscal_views.fiscal_lookup, name='settings_fiscal_lookup'),
    path('configuracoes/parametros-fiscais/<str:kind>/', fiscal_views.fiscal_codes, name='settings_fiscal_codes'),
    path('configuracoes/parametros-fiscais/<str:kind>/<int:pk>/', fiscal_views.fiscal_codes, name='settings_fiscal_edit'),
    path('configuracoes/parametros-fiscais/<str:kind>/<int:pk>/excluir/', fiscal_views.fiscal_delete, name='settings_fiscal_delete'),
    path('configuracoes/propostas/', proposal_settings_views.proposals, name='settings_proposals'),
    path('configuracoes/propostas/condicoes/<int:pk>/', proposal_settings_views.proposals, name='settings_payment_edit'),
    path('configuracoes/propostas/condicoes/<int:pk>/excluir/', proposal_settings_views.condition_delete, name='settings_payment_delete'),
    path('configuracoes/cadastros/', registration_views.registrations, name='settings_registrations'),
    path('configuracoes/cadastros/<str:kind>/', registration_views.registration, name='settings_registration'),
    path('configuracoes/cadastros/<str:kind>/<int:pk>/', registration_views.registration, name='settings_registration_edit'),
    path('configuracoes/cadastros/<str:kind>/<int:pk>/excluir/', registration_views.registration_delete, name='settings_registration_delete'),
    path('configuracoes/parametros/', registration_views.parameters, name='settings_parameters'),
    path('configuracoes/grupos/', group_views.groups, name='settings_groups'),
    path('configuracoes/grupos/<int:pk>/', group_views.groups, name='settings_group_edit'),
    path('configuracoes/grupos/<int:pk>/excluir/', group_views.group_delete, name='settings_group_delete'),
    path('configuracoes/', kanban_views.settings_home, name='settings_home'),
    path('configuracoes/gestao-comercial/', kanban_views.commercial_settings, name='commercial_settings'),
    path('configuracoes/gestao-comercial/colunas/nova/', kanban_views.column_edit, name='column_create'),
    path('configuracoes/gestao-comercial/colunas/<int:pk>/', kanban_views.column_edit, name='column_edit'),
    path('configuracoes/gestao-comercial/colunas/<int:pk>/excluir/', kanban_views.column_delete, name='column_delete'),
    path('pedidos/kanban/', kanban_views.order_kanban, name='order_kanban'),
    path('pedidos/<int:pk>/mover/', kanban_views.order_move, name='order_move'),
    path('pedidos/', order_views.order_list, name='order_list'),
    path('pedidos/novo/', order_views.order_edit, name='order_create'),
    path('pedidos/<int:pk>/', order_views.order_edit, name='order_edit'),
    path('login/', views.AccountLoginView.as_view(), name='login'),
    path('sair/', LogoutView.as_view(), name='logout'),
    path('', views.companies, name='companies'),
    path('empresas/nova/', views.company_create, name='company_create'),
    path('inicio/', views.dashboard, name='dashboard'),
    path('modulos/<slug:slug>/', views.module, name='module'),
    path('admin/', admin.site.urls),
]

if settings.MD21_SSO_ENABLED:
    urlpatterns += [path('sso/', include('md21_sso.urls'))]
