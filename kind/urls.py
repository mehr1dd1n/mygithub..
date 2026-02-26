from django.urls import path
from . import views

app_name = 'kind'

urlpatterns = [
    path('', views.index, name='index'),
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('create-repo/', views.create_repository_page, name='create_repo'),
    path('create-repo/submit/', views.create_repository, name='create_repository'),
    path('<str:username>/<str:repo_name>/upload/', views.upload_file_page, name='upload_file_page'),
    path('<str:username>/<str:repo_name>/upload/submit/', views.upload_file, name='upload_file'),
    path('<str:username>/<str:repo_name>/', views.view_repository, name='view_repository'),
    path('<str:username>/<str:repo_name>.git/', views.git_http_backend, name='git_http_backend'),
    path('<str:username>/<str:repo_name>/info/', views.get_repo_info, name='repo_info'),
    path('<str:username>/<str:repo_name>/delete/', views.delete_repository, name='delete_repository'),
    path('<str:username>/<str:repo_name>/file/<path:file_path>/', views.view_file, name='view_file'),
]