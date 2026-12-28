from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class TaxScopeMigrationTests(TransactionTestCase):
    def test_existing_scopes_and_versions_are_preserved(self):
        before=('core','0015_tax_calculation_rules')
        after=('core','0016_tax_rule_product_family_scope')
        executor=MigrationExecutor(connection)
        try:
            executor.migrate([before])
            apps=executor.loader.project_state([before]).apps
            Company=apps.get_model('core','Company')
            Product=apps.get_model('core','Product')
            Rule=apps.get_model('core','TaxCalculationRule')
            Revision=apps.get_model('core','TaxRuleRevision')
            company=Company.objects.create(name='Migração de alcance')
            product=Product.objects.create(company=company,name='Produto')
            cases=[('all',None,''),('product',product.pk,''),('ncm',None,'12345678'),('combined',product.pk,'12345678')]
            saved=[]
            for expected,pk,ncms in cases:
                rule=Rule.objects.create(company=company,name=expected,tax='icms',product_id=pk,ncms=ncms,version=1)
                snapshot={'product':pk,'ncms':ncms,'version':1}
                Revision.objects.create(rule=rule,version=1,snapshot=snapshot)
                saved.append((rule.pk,expected,pk,ncms,snapshot))
            executor=MigrationExecutor(connection);executor.migrate([after])
            apps=executor.loader.project_state([after]).apps
            Rule=apps.get_model('core','TaxCalculationRule')
            Revision=apps.get_model('core','TaxRuleRevision')
            for pk,expected,product_id,ncms,snapshot in saved:
                rule=Rule.objects.get(pk=pk)
                self.assertEqual((rule.application_scope,rule.product_id,rule.ncms,rule.version),(expected,product_id,ncms,1))
                self.assertEqual(Revision.objects.get(rule_id=pk).snapshot,snapshot)
        finally:
            executor=MigrationExecutor(connection)
            executor.migrate(executor.loader.graph.leaf_nodes())
