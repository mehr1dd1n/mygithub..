from django.db import models
from django.contrib.auth.models import User
import os


def repo_upload_path(instance, filename):
    return f'repos/{instance.repository.owner.username}/{instance.repository.name}/{filename}'


class Repository(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    is_private = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='repositories')

    repo_path = models.CharField(max_length=500, blank=True)

    class Meta:
        unique_together = ['owner', 'name']

    def __str__(self):
        return f"{self.owner.username}/{self.name}"

    def save(self, *args, **kwargs):
        if not self.repo_path:
            self.repo_path = f"repos/{self.owner.username}/{self.name}"
            os.makedirs(os.path.join('media', self.repo_path), exist_ok=True)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return f"/{self.owner.username}/{self.name}/"


class RepositoryFile(models.Model):
    repository = models.ForeignKey(Repository, on_delete=models.CASCADE, related_name='files')
    file = models.FileField(upload_to=repo_upload_path)
    file_name = models.CharField(max_length=255)
    file_path = models.CharField(max_length=500)
    is_directory = models.BooleanField(default=False)
    size = models.BigIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ['repository', 'file_path']

    def __str__(self):
        return self.file_path


class Commit(models.Model):
    repository = models.ForeignKey(Repository, on_delete=models.CASCADE, related_name='commits')
    commit_hash = models.CharField(max_length=40, unique=True)
    message = models.TextField()
    author = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    author_name = models.CharField(max_length=100)
    author_email = models.EmailField()
    created_at = models.DateTimeField()

    def __str__(self):
        return f"{self.commit_hash[:8]} - {self.message[:50]}"


class Branch(models.Model):
    repository = models.ForeignKey(Repository, on_delete=models.CASCADE, related_name='branches')
    name = models.CharField(max_length=100)
    commit = models.ForeignKey(Commit, on_delete=models.CASCADE)
    is_default = models.BooleanField(default=False)

    class Meta:
        unique_together = ['repository', 'name']

    def __str__(self):
        return f"{self.repository.name}/{self.name}"