from django.urls import path
from . import views

app_name = 'dashboard'

urlpatterns = [
    path('', views.PublicWebsiteView.as_view(), name='website'),
    path('dashboard/', views.DashboardHomeView.as_view(), name='home'),
    path('api/data/', views.DashboardApiView.as_view(), name='api_data'),
    path('inquiries/', views.InquiryListView.as_view(), name='inquiry_list'),
    path('inquiries/<int:pk>/status/', views.InquiryUpdateStatusView.as_view(), name='inquiry_update_status'),
    path('inquiries/<int:pk>/delete/', views.InquiryDeleteView.as_view(), name='inquiry_delete'),

    # Public website feedback
    path('feedback/', views.WebsiteFeedbackCreateView.as_view(), name='submit_feedback'),

    # ERP feedback moderation
    path('feedback/manage/', views.FeedbackListView.as_view(), name='feedback_list'),
    path('feedback/manage/<int:pk>/status/', views.FeedbackUpdateStatusView.as_view(), name='feedback_update_status'),
    path('feedback/manage/<int:pk>/delete/', views.FeedbackDeleteView.as_view(), name='feedback_delete'),
]
