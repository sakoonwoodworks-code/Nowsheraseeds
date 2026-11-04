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
]
