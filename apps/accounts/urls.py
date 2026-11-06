from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    path('login/', views.UserLoginView.as_view(), name='login'),
    path('logout/', views.UserLogoutView.as_view(), name='logout'),
    path('select-module/', views.SelectModuleView.as_view(), name='select_module'),
    path('users/', views.UserListView.as_view(), name='user_list'),
    path('users/add/', views.UserCreateView.as_view(), name='user_create'),
    path('users/<int:pk>/edit/', views.UserUpdateView.as_view(), name='user_update'),
    path('users/<int:pk>/password/', views.UserPasswordChangeView.as_view(), name='user_password_change'),
    path('users/<int:pk>/delete/', views.UserDeleteView.as_view(), name='user_delete'),
    path('users/<int:pk>/permissions/', views.UserPermissionView.as_view(), name='user_permissions'),
    path('audit-logs/', views.AuditLogListView.as_view(), name='audit_logs'),
]
