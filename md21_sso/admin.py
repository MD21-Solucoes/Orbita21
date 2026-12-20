from django.contrib import admin
from .models import IdentityLink
@admin.register(IdentityLink)
class LinkAdmin(admin.ModelAdmin):
    list_display=('user','issuer','subject','active')
    search_fields=('user__username','subject')
    list_filter=('active',)
