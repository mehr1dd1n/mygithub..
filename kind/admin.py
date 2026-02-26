from django.contrib import admin
from .models import Repository, RepositoryFile, Commit, Branch

@admin.register(Repository)
class RepositoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'owner', 'is_private', 'created_at', 'updated_at']
    list_filter = ['is_private', 'created_at']
    search_fields = ['name', 'description', 'owner__username']
    raw_id_fields = ['owner']

@admin.register(RepositoryFile)
class RepositoryFileAdmin(admin.ModelAdmin):
    list_display = ['file_name', 'repository', 'is_directory', 'size', 'updated_at']
    list_filter = ['is_directory', 'created_at']
    search_fields = ['file_name', 'file_path']

@admin.register(Commit)
class CommitAdmin(admin.ModelAdmin):
    list_display = ['commit_hash', 'repository', 'author_name', 'created_at']
    list_filter = ['created_at']
    search_fields = ['commit_hash', 'message', 'author_name']

@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ['name', 'repository', 'is_default']
    list_filter = ['is_default']
    search_fields = ['name']