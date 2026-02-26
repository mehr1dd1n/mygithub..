from rest_framework import serializers
from django.contrib.auth.models import User
from kind.models import Repository, RepositoryFile, Commit, Branch
from django.contrib.auth.password_validation import validate_password


class UserSerializer(serializers.ModelSerializer):
    """Foydalanuvchi serializatori"""

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name', 'date_joined']
        read_only_fields = ['id', 'date_joined']


class UserRegistrationSerializer(serializers.ModelSerializer):
    """Ro'yxatdan o'tish serializatori"""

    password = serializers.CharField(write_only=True, required=True, validators=[validate_password])
    password2 = serializers.CharField(write_only=True, required=True)

    class Meta:
        model = User
        fields = ['username', 'email', 'password', 'password2', 'first_name', 'last_name']

    def validate(self, attrs):
        if attrs['password'] != attrs['password2']:
            raise serializers.ValidationError({"password": "Password fields didn't match."})
        return attrs

    def create(self, validated_data):
        validated_data.pop('password2')
        user = User.objects.create_user(**validated_data)
        return user


class RepositorySerializer(serializers.ModelSerializer):
    """Repository serializatori"""

    owner = UserSerializer(read_only=True)
    file_count = serializers.SerializerMethodField()
    commit_count = serializers.SerializerMethodField()

    class Meta:
        model = Repository
        fields = [
            'id', 'name', 'description', 'is_private',
            'created_at', 'updated_at', 'owner',
            'file_count', 'commit_count', 'repo_path'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'owner', 'repo_path']

    def get_file_count(self, obj):
        return RepositoryFile.objects.filter(repository=obj).count()

    def get_commit_count(self, obj):
        return Commit.objects.filter(repository=obj).count()


class RepositoryCreateSerializer(serializers.ModelSerializer):
    """Repository yaratish serializatori"""

    class Meta:
        model = Repository
        fields = ['name', 'description', 'is_private']

    def validate_name(self, value):
        if not value.replace('-', '').replace('_', '').isalnum():
            raise serializers.ValidationError(
                "Repository nomida faqat harflar, raqamlar, - va _ bo'lishi mumkin"
            )
        return value


class RepositoryFileSerializer(serializers.ModelSerializer):
    """Fayl serializatori"""

    repository_name = serializers.CharField(source='repository.name', read_only=True)

    class Meta:
        model = RepositoryFile
        fields = [
            'id', 'file_name', 'file_path', 'is_directory',
            'size', 'created_at', 'updated_at', 'repository', 'repository_name'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'size']


class CommitSerializer(serializers.ModelSerializer):
    """Commit serializatori"""

    author_name = serializers.CharField(read_only=True)
    repository_name = serializers.CharField(source='repository.name', read_only=True)

    class Meta:
        model = Commit
        fields = [
            'id', 'commit_hash', 'message', 'author', 'author_name',
            'author_email', 'created_at', 'repository', 'repository_name'
        ]
        read_only_fields = ['id', 'commit_hash', 'created_at']


class BranchSerializer(serializers.ModelSerializer):
    """Branch serializatori"""

    commit_hash = serializers.CharField(source='commit.commit_hash', read_only=True)

    class Meta:
        model = Branch
        fields = ['id', 'name', 'is_default', 'repository', 'commit', 'commit_hash']
        read_only_fields = ['id']


class TokenSerializer(serializers.Serializer):
    """Token serializatori"""
    token = serializers.CharField()
    user = UserSerializer()


# Upload serializatorlari
class FileUploadSerializer(serializers.Serializer):
    """Fayl yuklash serializatori"""
    files = serializers.ListField(
        child=serializers.FileField(),
        allow_empty=False,
        max_length=10
    )
    commit_message = serializers.CharField(required=False, default="Files uploaded via API")
    create_folder = serializers.BooleanField(required=False, default=False)
    folder_name = serializers.CharField(required=False, allow_blank=True)
    is_folder_upload = serializers.BooleanField(required=False, default=False)

    def validate_files(self, value):
        if len(value) > 10:
            raise serializers.ValidationError("10 tadan ortiq fayl yuklash mumkin emas")

        for file in value:
            if file.size > 100 * 1024 * 1024:  # 100 MB
                raise serializers.ValidationError(f"{file.name} fayli hajmi 100 MB dan katta")

        return value


class FolderUploadSerializer(serializers.Serializer):
    """Papka yuklash serializatori"""
    files = serializers.ListField(
        child=serializers.FileField(),
        allow_empty=False
    )
    commit_message = serializers.CharField(required=False, default="Folder uploaded via API")
    folder_name = serializers.CharField(required=False, allow_blank=True)


# Response serializatorlari
class ResponseSerializer(serializers.Serializer):
    """Umumiy response serializatori"""
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = serializers.DictField(required=False)


class ErrorResponseSerializer(serializers.Serializer):
    """Xatolik response serializatori"""
    error = serializers.CharField()
    details = serializers.DictField(required=False)