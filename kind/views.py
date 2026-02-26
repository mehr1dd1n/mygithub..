from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.models import User
from django.contrib import messages
from django.http import HttpResponse, JsonResponse, Http404
from django.views.decorators.http import require_POST
from django.conf import settings
from .models import Repository, RepositoryFile, Commit, Branch
import os
import shutil
import git
from datetime import datetime


def get_git_repo_path(username, repo_name):
    return os.path.join(settings.MEDIA_ROOT, 'repos', username, f'{repo_name}.git')


def init_bare_repo(username, repo_name):
    """Yangi bare git repository yaratish"""
    repo_path = get_git_repo_path(username, repo_name)
    if not os.path.exists(repo_path):
        os.makedirs(repo_path)
        repo = git.Repo.init(repo_path, bare=True)
        return repo
    return None


def get_files_from_repo(username, repo_name, path=''):
    base_path = os.path.join(settings.MEDIA_ROOT, 'repos', username, repo_name)
    current_path = os.path.join(base_path, path) if path else base_path

    files = []
    if os.path.exists(current_path):
        for item in os.listdir(current_path):
            item_path = os.path.join(current_path, item)
            if item == '.git' or item.endswith('.git'):
                continue

            files.append({
                'name': item,
                'path': os.path.join(path, item) if path else item,
                'is_dir': os.path.isdir(item_path),
                'size': os.path.getsize(item_path) if os.path.isfile(item_path) else 0,
                'modified': datetime.fromtimestamp(os.path.getmtime(item_path))
            })

    files.sort(key=lambda x: (not x['is_dir'], x['name'].lower()))
    return files


def get_readme_content(username, repo_name):
    base_path = os.path.join(settings.MEDIA_ROOT, 'repos', username, repo_name)

    readme_variants = ['README.md', 'README.txt', 'README', 'readme.md']

    for variant in readme_variants:
        readme_path = os.path.join(base_path, variant)
        if os.path.exists(readme_path):
            try:
                with open(readme_path, 'r', encoding='utf-8') as f:
                    return f.read()
            except:
                pass
    return None


def index(request):
    if request.user.is_authenticated:
        repositories = Repository.objects.filter(owner=request.user).order_by('-updated_at')
        return render(request, 'index.html', {'repositories': repositories})
    return render(request, 'index.html')


def register_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        password = request.POST.get('password')
        password2 = request.POST.get('password2')

        if password != password2:
            messages.error(request, "Parollar mos kelmadi")
            return render(request, 'register.html')

        if User.objects.filter(username=username).exists():
            messages.error(request, "Bunday foydalanuvchi allaqachon mavjud")
            return render(request, 'register.html')

        if User.objects.filter(email=email).exists():
            messages.error(request, "Bu email allaqachon ishlatilgan")
            return render(request, 'register.html')

        user = User.objects.create_user(username=username, email=email, password=password)
        login(request, user)
        messages.success(request, "Muvaffaqiyatli ro'yxatdan o'tdingiz!")
        return redirect('index')

    return render(request, 'register.html')


def login_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')

        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, f"Xush kelibsiz, {username}!")
            return redirect('index')
        else:
            messages.error(request, "Login yoki parol xato")

    return render(request, 'register.html')


def logout_view(request):
    logout(request)
    messages.info(request, "Siz tizimdan chiqdingiz")
    return redirect('index')


@login_required
@require_POST
def create_repository(request):
    """Yangi repository yaratish"""
    repo_name = request.POST.get('repo_name')
    description = request.POST.get('description', '')
    is_private = request.POST.get('is_private') == 'on'

    # Validatsiya
    if not repo_name:
        messages.error(request, "Repository nomi kiritilishi shart")
        return redirect('kind:index')  # <-- namespace bilan

    if not repo_name.replace('-', '').replace('_', '').isalnum():
        messages.error(request, "Repository nomida faqat harflar, raqamlar, - va _ bo'lishi mumkin")
        return redirect('kind:index')  # <-- namespace bilan

    # Mavjudligini tekshirish
    if Repository.objects.filter(owner=request.user, name=repo_name).exists():
        messages.error(request, "Bu nom bilan repository allaqachon mavjud")
        return redirect('kind:index')  # <-- namespace bilan

    # Git repository yaratish
    init_bare_repo(request.user.username, repo_name)

    # Ma'lumotlar bazasiga saqlash
    repo = Repository.objects.create(
        name=repo_name,
        description=description,
        is_private=is_private,
        owner=request.user
    )

    messages.success(request, f"{repo_name} repository muvaffaqiyatli yaratildi!")

    # TO'G'RI YO'L: namespace bilan redirect
    return redirect('kind:view_repository', username=request.user.username, repo_name=repo_name)


def view_repository(request, username, repo_name):

    user = get_object_or_404(User, username=username)

    repo = get_object_or_404(Repository, owner=user, name=repo_name)

    if repo.is_private and (not request.user.is_authenticated or request.user != user):
        messages.error(request, "Bu repository maxfiy")
        return redirect('index')

    files = get_files_from_repo(username, repo_name)

    readme_content = get_readme_content(username, repo_name)

    commits = []
    branches = []
    git_repo_path = get_git_repo_path(username, repo_name)

    if os.path.exists(git_repo_path):
        try:
            git_repo = git.Repo(git_repo_path)

            branches = [branch.name for branch in git_repo.branches]

            if branches:
                default_branch = request.GET.get('branch', branches[0] if branches else 'main')
                try:
                    commits_list = list(git_repo.iter_commits(default_branch, max_count=10))
                    commits = [{
                        'hash': commit.hexsha[:8],
                        'message': commit.message.strip(),
                        'author': str(commit.author),
                        'date': commit.committed_datetime,
                        'full_hash': commit.hexsha
                    } for commit in commits_list]
                except:
                    pass
        except:
            pass

    # Clone URL
    clone_url = f'http://{request.get_host()}/{username}/{repo_name}.git'

    context = {
        'repo': repo,
        'files': files,
        'commits': commits,
        'branches': branches,
        'current_branch': request.GET.get('branch', branches[0] if branches else 'main'),
        'readme_content': readme_content,
        'clone_url': clone_url,
        'is_owner': request.user.is_authenticated and request.user == user
    }

    return render(request, 'repository.html', context)


def view_file(request, username, repo_name, file_path):
    """Repository ichidagi faylni ko'rish"""
    user = get_object_or_404(User, username=username)
    repo = get_object_or_404(Repository, owner=user, name=repo_name)

    # Private repository tekshirish
    if repo.is_private and (not request.user.is_authenticated or request.user != user):
        raise Http404("Repository topilmadi")

    file_full_path = os.path.join(settings.MEDIA_ROOT, 'repos', username, repo_name, file_path)

    if not os.path.exists(file_full_path) or os.path.isdir(file_full_path):
        raise Http404("Fayl topilmadi")

    file_extension = os.path.splitext(file_path)[1].lower()

    if file_extension in ['.jpg', '.jpeg', '.png', '.gif', '.svg', '.webp']:
        from django.http import FileResponse
        return FileResponse(open(file_full_path, 'rb'))

    try:
        with open(file_full_path, 'r', encoding='utf-8') as f:
            content = f.read()
    except UnicodeDecodeError:
        content = None

    context = {
        'repo': repo,
        'file_path': file_path,
        'file_name': os.path.basename(file_path),
        'content': content,
        'is_binary': content is None,
        'file_extension': file_extension,
        'is_owner': request.user.is_authenticated and request.user == user
    }

    return render(request, 'view_file.html', context)


def git_http_backend(request, username, repo_name):

    return HttpResponse(
        "Git HTTP backend hozircha ishga tushirilmagan. "
        "Repository ni clone qilish uchun SSH dan foydalaning.",
        status=501
    )


def get_repo_info(request, username, repo_name):
    user = get_object_or_404(User, username=username)
    repo = get_object_or_404(Repository, owner=user, name=repo_name)

    if repo.is_private and (not request.user.is_authenticated or request.user != user):
        return JsonResponse({'error': 'Repository maxfiy'}, status=403)

    data = {
        'name': repo.name,
        'description': repo.description,
        'is_private': repo.is_private,
        'created_at': repo.created_at.isoformat(),
        'updated_at': repo.updated_at.isoformat(),
        'owner': repo.owner.username,
        'clone_url': f'http://{request.get_host()}/{username}/{repo_name}.git',
        'files_count': len(get_files_from_repo(username, repo_name))
    }

    return JsonResponse(data)


@login_required
def delete_repository(request, username, repo_name):
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)

    user = get_object_or_404(User, username=username)

    if request.user != user:
        return JsonResponse({'error': 'Ruxsat yo\'q'}, status=403)

    repo = get_object_or_404(Repository, owner=user, name=repo_name)

    repo_path = os.path.join(settings.MEDIA_ROOT, 'repos', username, repo_name)
    git_repo_path = get_git_repo_path(username, repo_name)

    try:
        if os.path.exists(repo_path):
            shutil.rmtree(repo_path)
        if os.path.exists(git_repo_path):
            shutil.rmtree(git_repo_path)

        repo.delete()

        messages.success(request, f"{repo_name} repository o'chirildi")
        return redirect('index')
    except Exception as e:
        messages.error(request, f"Xatolik yuz berdi: {str(e)}")
        return redirect('view_repository', username=username, repo_name=repo_name)


from django.views.decorators.csrf import csrf_exempt  # <-- Qo'shing


@csrf_exempt  # <-- Shu decoratorni qo'shing
def login_view(request):
    """Kirish"""
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')

        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, f"Xush kelibsiz, {username}!")
            return redirect('kind:index')
        else:
            messages.error(request, "Login yoki parol xato")

    return render(request, 'login.html')

def logout_view(request):
    logout(request)
    messages.info(request, "Siz tizimdan chiqdingiz")
    return redirect('kind:index')

@login_required
def delete_repository(request, username, repo_name):
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)

    user = get_object_or_404(User, username=username)

    if request.user != user:
        return JsonResponse({'error': 'Ruxsat yo\'q'}, status=403)

    repo = get_object_or_404(Repository, owner=user, name=repo_name)

    repo_path = os.path.join(settings.MEDIA_ROOT, 'repos', username, repo_name)
    git_repo_path = get_git_repo_path(username, repo_name)

    try:
        if os.path.exists(repo_path):
            shutil.rmtree(repo_path)
        if os.path.exists(git_repo_path):
            shutil.rmtree(git_repo_path)

        repo.delete()

        messages.success(request, f"{repo_name} repository o'chirildi")
        return redirect('kind:index')  # <-- namespace bilan
    except Exception as e:
        messages.error(request, f"Xatolik yuz berdi: {str(e)}")
        return redirect('kind:view_repository', username=username, repo_name=repo_name)


@login_required
def create_repository_page(request):
    """Repository yaratish sahifasi"""
    return render(request, 'create_repo.html')


@login_required
@require_POST
def create_repository(request):
    """Yangi repository yaratish (POST)"""
    repo_name = request.POST.get('repo_name')
    description = request.POST.get('description', '')
    is_private = request.POST.get('repo_type') == 'private'

    # Qo'shimcha parametrlar
    add_readme = request.POST.get('add_readme') == 'on'
    add_gitignore = request.POST.get('add_gitignore') == 'on'
    add_license = request.POST.get('add_license') == 'on'
    gitignore_template = request.POST.get('gitignore_template', 'python')
    license_template = request.POST.get('license_template', 'mit')
    default_branch = request.POST.get('default_branch', 'main')

    # Validatsiya
    if not repo_name:
        messages.error(request, "Repository nomi kiritilishi shart")
        return redirect('kind:create_repository_page')

    if not repo_name.replace('-', '').replace('_', '').isalnum():
        messages.error(request, "Repository nomida faqat harflar, raqamlar, - va _ bo'lishi mumkin")
        return redirect('kind:create_repository_page')

    # Mavjudligini tekshirish
    if Repository.objects.filter(owner=request.user, name=repo_name).exists():
        messages.error(request, "Bu nom bilan repository allaqachon mavjud")
        return redirect('kind:create_repository_page')

    # Git repository yaratish
    init_bare_repo(request.user.username, repo_name)

    # Agar boshlang'ich fayllar kerak bo'lsa, ularni yaratish
    repo_path = os.path.join(settings.MEDIA_ROOT, 'repos', request.user.username, repo_name)

    if add_readme:
        readme_path = os.path.join(repo_path, 'README.md')
        with open(readme_path, 'w', encoding='utf-8') as f:
            f.write(f"# {repo_name}\n\n")
            if description:
                f.write(f"{description}\n\n")
            f.write("## Loyiha haqida\n\n")
            f.write("Bu loyiha My GitHub platformasida yaratilgan.\n")

    if add_gitignore:
        gitignore_path = os.path.join(repo_path, '.gitignore')
        gitignore_content = get_gitignore_template(gitignore_template)
        with open(gitignore_path, 'w', encoding='utf-8') as f:
            f.write(gitignore_content)

    if add_license:
        license_path = os.path.join(repo_path, 'LICENSE')
        license_content = get_license_template(license_template, request.user.username)
        with open(license_path, 'w', encoding='utf-8') as f:
            f.write(license_content)

    # Ma'lumotlar bazasiga saqlash
    repo = Repository.objects.create(
        name=repo_name,
        description=description,
        is_private=is_private,
        owner=request.user
    )

    messages.success(request, f"✨ {repo_name} repository muvaffaqiyatli yaratildi!")
    return redirect('kind:view_repository', username=request.user.username, repo_name=repo_name)


import os
import shutil
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile


@login_required
def upload_file_page(request, username, repo_name):
    """Fayl yuklash sahifasi"""
    user = get_object_or_404(User, username=username)
    repo = get_object_or_404(Repository, owner=user, name=repo_name)

    # Private repository tekshirish
    if repo.is_private and request.user != user:
        messages.error(request, "Bu repository maxfiy")
        return redirect('kind:index')

    # Faqat repository egasi fayl yuklay oladi
    if request.user != user:
        messages.error(request, "Faqat repository egasi fayl yuklay oladi")
        return redirect('kind:view_repository', username=username, repo_name=repo_name)

    return render(request, 'upload_file.html', {'repo': repo})


@login_required
@require_POST
def upload_file(request, username, repo_name):
    """Fayllarni yuklash"""
    user = get_object_or_404(User, username=username)
    repo = get_object_or_404(Repository, owner=user, name=repo_name)

    # Faqat repository egasi fayl yuklay oladi
    if request.user != user:
        return JsonResponse({'error': 'Ruxsat yo\'q'}, status=403)

    files = request.FILES.getlist('files')
    commit_message = request.POST.get('commit_message', 'Fayllar yuklandi')
    create_folder = request.POST.get('create_folder') == 'on'
    folder_name = request.POST.get('folder_name', '')
    overwrite = request.POST.get('overwrite') == 'on'
    create_branch = request.POST.get('create_branch') == 'on'
    branch_name = request.POST.get('branch_name', '')

    # Validatsiya
    if not files:
        return JsonResponse({'error': 'Fayl tanlanmagan'}, status=400)

    if len(files) > 10:
        return JsonResponse({'error': '10 tadan ortiq fayl yuklash mumkin emas'}, status=400)

    # Repository path
    repo_path = os.path.join(settings.MEDIA_ROOT, 'repos', username, repo_name)
    os.makedirs(repo_path, exist_ok=True)

    # Agar yangi branch yaratish kerak bo'lsa
    if create_branch and branch_name and GIT_AVAILABLE:
        try:
            git_repo_path = get_git_repo_path(username, repo_name)
            if os.path.exists(git_repo_path):
                git_repo = git.Repo(git_repo_path)
                if branch_name not in [b.name for b in git_repo.branches]:
                    # Yangi branch yaratish
                    git_repo.git.branch(branch_name)
        except Exception as e:
            print(f"Branch yaratishda xatolik: {e}")

    uploaded_files = []
    errors = []

    for file in files:
        # Fayl hajmini tekshirish (100 MB)
        if file.size > 100 * 1024 * 1024:
            errors.append(f"{file.name}: Fayl hajmi 100 MB dan katta")
            continue

        # Fayl yo'lini tayyorlash
        if create_folder and folder_name:
            file_path = os.path.join(folder_name, file.name)
        else:
            file_path = file.name

        full_path = os.path.join(repo_path, file_path)
        file_dir = os.path.dirname(full_path)

        # Papka yaratish
        os.makedirs(file_dir, exist_ok=True)

        # Fayl mavjudligini tekshirish
        if os.path.exists(full_path) and not overwrite:
            errors.append(f"{file.name}: Fayl allaqachon mavjud")
            continue

        try:
            # Faylni saqlash
            with open(full_path, 'wb+') as destination:
                for chunk in file.chunks():
                    destination.write(chunk)

            uploaded_files.append(file.name)

            # RepositoryFile modelga saqlash
            RepositoryFile.objects.create(
                repository=repo,
                file_name=file.name,
                file_path=file_path,
                is_directory=False,
                size=file.size
            )

        except Exception as e:
            errors.append(f"{file.name}: {str(e)}")

    # Agar Git mavjud bo'lsa, commit yaratish
    if GIT_AVAILABLE and uploaded_files:
        try:
            git_repo_path = get_git_repo_path(username, repo_name)
            if os.path.exists(git_repo_path):
                git_repo = git.Repo(git_repo_path)

                # Yangi branchga o'tish
                if create_branch and branch_name:
                    try:
                        git_repo.git.checkout(branch_name)
                    except:
                        pass

                # Commit yaratish
                git_repo.index.add(uploaded_files)
                git_repo.index.commit(commit_message)
        except Exception as e:
            print(f"Git commit yaratishda xatolik: {e}")

    # Natija
    if errors:
        return JsonResponse({
            'success': True,
            'uploaded': uploaded_files,
            'errors': errors,
            'message': f"{len(uploaded_files)} ta fayl yuklandi, {len(errors)} ta xatolik"
        })
    else:
        return JsonResponse({
            'success': True,
            'uploaded': uploaded_files,
            'message': f"{len(uploaded_files)} ta fayl muvaffaqiyatli yuklandi"
        })


