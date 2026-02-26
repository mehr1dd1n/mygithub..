from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'users', views.UserViewSet)
router.register(r'repositories', views.RepositoryViewSet)
router.register(r'files', views.FileViewSet)
router.register(r'commits', views.CommitViewSet)
router.register(r'branches', views.BranchViewSet)

urlpatterns = [
    path('auth/register/', views.register, name='api_register'),
    path('auth/login/', views.login, name='api_login'),
    path('auth/logout/', views.logout, name='api_logout'),
    path('auth/me/', views.get_current_user, name='api_me'),

    path('search/', views.search, name='api_search'),

    path('health/', views.health_check, name='api_health'),

    path('', include(router.urls)),
]