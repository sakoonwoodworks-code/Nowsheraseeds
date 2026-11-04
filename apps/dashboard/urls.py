from django.urls import path
from . import views

app_name = 'dashboard'

urlpatterns = [
    path('', views.PublicWebsiteView.as_view(), name='website'),
    path('dashboard/', views.DashboardHomeView.as_view(), name='home'),
    path('api/data/', views.DashboardApiView.as_view(), name='api_data'),
]
