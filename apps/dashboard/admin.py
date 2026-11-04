from django.contrib import admin
from .models import WebsiteInquiry, WebsiteFeedback

@admin.register(WebsiteInquiry)
class WebsiteInquiryAdmin(admin.ModelAdmin):
    list_display = ('inquiry_no', 'name', 'phone', 'crop_interest', 'quantity', 'status', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('inquiry_no', 'name', 'phone', 'crop_interest', 'message')
    readonly_fields = ('inquiry_no', 'created_at', 'updated_at')


@admin.register(WebsiteFeedback)
class WebsiteFeedbackAdmin(admin.ModelAdmin):
    list_display = ('feedback_no', 'name', 'district', 'crop_interest', 'rating', 'status', 'created_at')
    list_filter = ('status', 'rating', 'created_at')
    search_fields = ('feedback_no', 'name', 'phone', 'district', 'crop_interest', 'message')
    readonly_fields = ('feedback_no', 'created_at', 'updated_at')
    actions = ('publish_feedback', 'hide_feedback')

    @admin.action(description="Publish selected feedback on the website")
    def publish_feedback(self, request, queryset):
        updated = queryset.update(status='Published')
        self.message_user(request, f"{updated} feedback entr{'y' if updated == 1 else 'ies'} published.")

    @admin.action(description="Hide selected feedback from the website")
    def hide_feedback(self, request, queryset):
        updated = queryset.update(status='Hidden')
        self.message_user(request, f"{updated} feedback entr{'y' if updated == 1 else 'ies'} hidden.")
