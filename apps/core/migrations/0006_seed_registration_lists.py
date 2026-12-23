from django.db import migrations


def seed(apps, schema_editor):
    Company=apps.get_model('core','Company')
    Customer=apps.get_model('core','Customer')
    Status=apps.get_model('core','CustomerStatus')
    Segment=apps.get_model('core','CustomerSegment')
    alias=schema_editor.connection.alias
    for company in Company.objects.using(alias).iterator():
        statuses=set(Customer.objects.using(alias).filter(company_id=company.pk).exclude(status='').values_list('status',flat=True)) | {'Lead','Ativo','Inativo'}
        segments=set(Customer.objects.using(alias).filter(company_id=company.pk).exclude(segment='').values_list('segment',flat=True))
        for name in statuses:
            Status.objects.using(alias).get_or_create(company_id=company.pk,name=name)
        for name in segments:
            Segment.objects.using(alias).get_or_create(company_id=company.pk,name=name)


class Migration(migrations.Migration):
    dependencies=[('core','0005_customertag_color_orderkanbancolumn_score_and_more')]
    operations=[migrations.RunPython(seed,migrations.RunPython.noop)]
