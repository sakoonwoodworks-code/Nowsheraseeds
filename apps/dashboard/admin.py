from django.contrib import admin
from .models import WebsiteInquiry

@admin.register(WebsiteInquiry)
class WebsiteInquiryAdmin(admin.ModelAdmin):
    list_display = ('inquiry_no', 'name', 'phone', 'crop_interest', 'quantity', 'status', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('inquiry_no', 'name', 'phone', 'crop_interest', 'message')
    readonly_fields = ('inquiry_no', 'created_at', 'updated_at')
