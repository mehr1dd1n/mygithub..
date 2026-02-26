from rest_framework import generics, status, viewsets, filters
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.authtoken.models import Token
from rest_framework.pagination import PageNumberPagination
from django.contrib.auth.models import User
from django.contrib.auth import authenticate
from django.shortcuts import get_object_or_404
from django.conf import settings
from kind.models import Repository, RepositoryFile, Commit, Branch
from kind.serializers import *
from kind.permissions import *
import os
import shutil
from datetime import datetime



@api_view(['POST'])
@permission_classes([AllowAny])
def register(request):
    """Ro'yxatdan o'tish API"""
    serializer = UserRegistrationSerializer(data=request.data)
    if serializer.is_valid():
        user = serializer.save()
        token, created = Token.objects.get_or_create(user=user)
        return Response({
            'token': token.key,
            'user': UserSerializer(user).data
        }, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([AllowAny])
def login(request):
    """Kirish API"""
    username = request.data.get('username')
    password = request.data.get('password')

    if not username or not password:
        return Response({
            'error': 'Username va password kiritilishi shart'
        }, status=status.HTTP_400_BAD_REQUEST)

    user = authenticate(username=username, password=password)

    if user:
        token, created = Token.objects.get_or_create(user=user)
        return Response({
            'token': token.key,
            'user': UserSerializer(user).data
        })

    return Response({
        'error': 'Username yoki password xato'
    }, status=status.HTTP_401_UNAUTHORIZED)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def logout(request):
    try:
        request.user.auth_token.delete()
        return Response({'message': 'Muvaffaqiyatli chiqildi'})
    except:
        return Response({'error': 'Xatolik yuz berdi'}, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_current_user(request):
    return Response(UserSerializer(request.user).data)



class UserViewSet(viewsets.ReadOnlyModelViewSet):
    """Foydalanuvchilar API"""
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    filter_backends = [filters.SearchFilter]
    search_fields = ['username', 'email']

    @action(detail=True, methods=['get'])
    def repositories(self, request, pk=None):
        user = self.get_object()
        repos = Repository.objects.filter(owner=user)

        if not request.user.is_authenticated or request.user != user:
            repos = repos.filter(is_private=False)

        page = self.paginate_queryset(repos)
        if page is not None:
            serializer = RepositorySerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = RepositorySerializer(repos, many=True)
        return Response(serializer.data)



class RepositoryViewSet(viewsets.ModelViewSet):
    queryset = Repository.objects.all()
    permission_classes = [IsAuthenticatedOrReadOnly, CanAccessRepository]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name', 'description']
    ordering_fields = ['name', 'created_at', 'updated_at']

    def get_serializer_class(self):
        if self.action == 'create':
            return RepositoryCreateSerializer
        return RepositorySerializer

    def get_queryset(self):
        user = self.request.user
        if user.is_authenticated:
            return Repository.objects.filter(
                kind.models.Q(is_private=False) | kind.models.Q(owner=user)
            )
        # Anonymous user - faqat public
        return Repository.objects.filter(is_private=False)

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    @action(detail=True, methods=['get'])
    def files(self, request, pk=None):
        """Repository fayllari"""
        repo = self.get_object()

        # Permission check
        if repo.is_private and repo.owner != request.user:
            return Response({'error': 'Permission denied'}, status=status.HTTP_403_FORBIDDEN)

        files = RepositoryFile.objects.filter(repository=repo)

        # Filter by path
        path = request.query_params.get('path', '')
        if path:
            files = files.filter(file_path__startswith=path)

        # Filter by directory
        is_dir = request.query_params.get('is_dir')
        if is_dir is not None:
            files = files.filter(is_directory=is_dir.lower() == 'true')

        page = self.paginate_queryset(files)
        if page is not None:
            serializer = RepositoryFileSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = RepositoryFileSerializer(files, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['get'])
    def commits(self, request, pk=None):
        """Repository commitlari"""
        repo = self.get_object()

        # Permission check
        if repo.is_private and repo.owner != request.user:
            return Response({'error': 'Permission denied'}, status=status.HTTP_403_FORBIDDEN)

        commits = Commit.objects.filter(repository=repo).order_by('-created_at')

        # Limit
        limit = request.query_params.get('limit', 20)
        commits = commits[:int(limit)]

        serializer = CommitSerializer(commits, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['get'])
    def branches(self, request, pk=None):
        """Repository branchlari"""
        repo = self.get_object()

        # Permission check
        if repo.is_private and repo.owner != request.user:
            return Response({'error': 'Permission denied'}, status=status.HTTP_403_FORBIDDEN)

        branches = Branch.objects.filter(repository=repo)
        serializer = BranchSerializer(branches, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['post'])
    def upload(self, request, pk=None):
        """Fayl yuklash"""
        repo = self.get_object()

        # Faqat owner yuklay oladi
        if repo.owner != request.user:
            return Response({'error': 'Permission denied'}, status=status.HTTP_403_FORBIDDEN)

        serializer = FileUploadSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        data = serializer.validated_data
        files = data['files']
        commit_message = data['commit_message']
        create_folder = data['create_folder']
        folder_name = data['folder_name']
        is_folder_upload = data['is_folder_upload']

        # Repository path
        repo_path = os.path.join(settings.MEDIA_ROOT, 'repos', repo.owner.username, repo.name)
        os.makedirs(repo_path, exist_ok=True)

        uploaded_files = []
        errors = []

        for file in files:
            try:
                # Determine file path
                if is_folder_upload and hasattr(file, '_name'):
                    # Preserve folder structure
                    file_path = file._name
                elif create_folder and folder_name:
                    file_path = os.path.join(folder_name, file.name)
                else:
                    file_path = file.name

                full_path = os.path.join(repo_path, file_path)
                file_dir = os.path.dirname(full_path)

                # Create directory
                os.makedirs(file_dir, exist_ok=True)

                # Save file
                with open(full_path, 'wb+') as destination:
                    for chunk in file.chunks():
                        destination.write(chunk)

                # Save to database
                repo_file, created = RepositoryFile.objects.get_or_create(
                    repository=repo,
                    file_path=file_path,
                    defaults={
                        'file_name': os.path.basename(file_path),
                        'is_directory': False,
                        'size': file.size
                    }
                )

                if not created:
                    # Update existing file
                    repo_file.size = file.size
                    repo_file.updated_at = datetime.now()
                    repo_file.save()

                uploaded_files.append(file_path)

            except Exception as e:
                errors.append(f"{file.name}: {str(e)}")

        # Create commit record
        if uploaded_files:
            # Generate fake commit hash (in production use git)
            import hashlib
            commit_hash = hashlib.sha1(
                f"{datetime.now()}{repo.name}{len(uploaded_files)}".encode()
            ).hexdigest()

            commit = Commit.objects.create(
                repository=repo,
                commit_hash=commit_hash[:40],
                message=commit_message,
                author=request.user,
                author_name=request.user.username,
                author_email=request.user.email,
                created_at=datetime.now()
            )

        response_data = {
            'uploaded': uploaded_files,
            'errors': errors,
            'message': f"{len(uploaded_files)} ta fayl yuklandi"
        }

        if errors:
            response_data['warning'] = f"{len(errors)} ta xatolik"

        return Response(response_data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'])
    def create_folder(self, request, pk=None):
        """Yangi papka yaratish"""
        repo = self.get_object()

        if repo.owner != request.user:
            return Response({'error': 'Permission denied'}, status=status.HTTP_403_FORBIDDEN)

        folder_name = request.data.get('folder_name')
        if not folder_name:
            return Response({'error': 'Folder name required'}, status=status.HTTP_400_BAD_REQUEST)

        repo_path = os.path.join(settings.MEDIA_ROOT, 'repos', repo.owner.username, repo.name)
        folder_path = os.path.join(repo_path, folder_name)

        try:
            os.makedirs(folder_path, exist_ok=True)

            repo_file, created = RepositoryFile.objects.get_or_create(
                repository=repo,
                file_path=folder_name,
                defaults={
                    'file_name': folder_name,
                    'is_directory': True,
                    'size': 0
                }
            )

            return Response({
                'message': 'Folder created successfully',
                'folder': RepositoryFileSerializer(repo_file).data
            })

        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ==================== FILE API ====================

class FileViewSet(viewsets.ReadOnlyModelViewSet):
    """Fayllar API"""
    queryset = RepositoryFile.objects.all()
    serializer_class = RepositoryFileSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        user = self.request.user
        if user.is_authenticated:
            # User can see files from public repos and own private repos
            return RepositoryFile.objects.filter(
                models.Q(repository__is_private=False) |
                models.Q(repository__owner=user)
            )
        return RepositoryFile.objects.filter(repository__is_private=False)

    @action(detail=True, methods=['get'])
    def download(self, request, pk=None):
        """Faylni yuklab olish"""
        file_obj = self.get_object()

        # Permission check
        if file_obj.repository.is_private and file_obj.repository.owner != request.user:
            return Response({'error': 'Permission denied'}, status=status.HTTP_403_FORBIDDEN)

        if file_obj.is_directory:
            return Response({'error': 'Cannot download directory'}, status=status.HTTP_400_BAD_REQUEST)

        file_path = os.path.join(
            settings.MEDIA_ROOT,
            'repos',
            file_obj.repository.owner.username,
            file_obj.repository.name,
            file_obj.file_path
        )

        if not os.path.exists(file_path):
            return Response({'error': 'File not found'}, status=status.HTTP_404_NOT_FOUND)

        from django.http import FileResponse
        return FileResponse(open(file_path, 'rb'), as_attachment=True, filename=file_obj.file_name)


# ==================== COMMIT API ====================

class CommitViewSet(viewsets.ReadOnlyModelViewSet):
    """Commitlar API"""
    queryset = Commit.objects.all()
    serializer_class = CommitSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['message', 'author_name', 'author_email']
    ordering_fields = ['created_at']

    def get_queryset(self):
        user = self.request.user
        if user.is_authenticated:
            return Commit.objects.filter(
                models.Q(repository__is_private=False) |
                models.Q(repository__owner=user)
            )
        return Commit.objects.filter(repository__is_private=False)


# ==================== BRANCH API ====================

class BranchViewSet(viewsets.ReadOnlyModelViewSet):
    """Branchlar API"""
    queryset = Branch.objects.all()
    serializer_class = BranchSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        user = self.request.user
        if user.is_authenticated:
            return Branch.objects.filter(
                models.Q(repository__is_private=False) |
                models.Q(repository__owner=user)
            )
        return Branch.objects.filter(repository__is_private=False)


# ==================== SEARCH API ====================

@api_view(['GET'])
@permission_classes([AllowAny])
def search(request):
    """Umumiy qidiruv API"""
    query = request.query_params.get('q', '')

    if not query:
        return Response({'error': 'Query parameter required'}, status=status.HTTP_400_BAD_REQUEST)

    results = {}

    users = User.objects.filter(username__icontains=query)[:5]
    results['users'] = UserSerializer(users, many=True).data

    if request.user.is_authenticated:
        repos = Repository.objects.filter(
            models.Q(name__icontains=query) | models.Q(description__icontains=query),
            models.Q(is_private=False) | models.Q(owner=request.user)
        )[:10]
    else:
        repos = Repository.objects.filter(
            models.Q(name__icontains=query) | models.Q(description__icontains=query),
            is_private=False
        )[:10]

    results['repositories'] = RepositorySerializer(repos, many=True).data

    return Response(results)



@api_view(['GET'])
@permission_classes([AllowAny])
def health_check(request):
    """API holatini tekshirish"""
    return Response({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'version': '1.0.0',
        'endpoints': [
            '/api/auth/register/',
            '/api/auth/login/',
            '/api/auth/logout/',
            '/api/auth/me/',
            '/api/users/',
            '/api/repositories/',
            '/api/files/',
            '/api/commits/',
            '/api/branches/',
            '/api/search/',
        ]
    })