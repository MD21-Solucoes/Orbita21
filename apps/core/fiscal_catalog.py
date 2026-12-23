from .models import FiscalCatalogLock


def lock_fiscal_catalog():
    FiscalCatalogLock.objects.get_or_create(pk=1)
    return FiscalCatalogLock.objects.select_for_update().get(pk=1)
