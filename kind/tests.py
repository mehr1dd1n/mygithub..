from django.test import TestCase
from django.contrib.auth.models import User
from .models import Repository


class RepositoryModelTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123'
        )

    def test_create_repository(self):
        repo = Repository.objects.create(
            name='test-repo',
            description='Test repository',
            owner=self.user
        )
        self.assertEqual(repo.name, 'test-repo')
        self.assertEqual(repo.owner.username, 'testuser')
        self.assertFalse(repo.is_private)

    def test_repository_str(self):
        repo = Repository.objects.create(
            name='test-repo',
            owner=self.user
        )
        self.assertEqual(str(repo), 'testuser/test-repo')