import json
import subprocess
from pathlib import Path

from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.http import FileResponse, HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt

from .auth import create_access_token, decode_token, jwt_required, token_pair
from .models import ProcessingHistory

User = get_user_model()

BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = BASE_DIR / "uploads"
RESULT_DIR = BASE_DIR / "results"
CPP_PROGRAM = BASE_DIR / "approxymationDenoiseALG2025"
CPP_PROGRAM_EXE = BASE_DIR / "approxymationDenoiseALG2025.exe"

UPLOAD_DIR.mkdir(exist_ok=True)
RESULT_DIR.mkdir(exist_ok=True)


# ── Служебные ──────────────────────────────────────────────────────────────

def health_check(_request):
    return JsonResponse({"status": "ok"}, status=200)


def home(_request):
    return JsonResponse({"message": "Server is running"}, status=200)


# ── JWT Auth ───────────────────────────────────────────────────────────────

@csrf_exempt
def login_api(request):
    if request.method != 'POST':
        return HttpResponse(status=405)
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    user = authenticate(
        username=data.get('username', ''),
        password=data.get('password', ''),
    )
    if user is None:
        return JsonResponse({'error': 'Неверное имя пользователя или пароль'}, status=401)

    return JsonResponse(token_pair(user))


@csrf_exempt
def register_api(request):
    if request.method != 'POST':
        return HttpResponse(status=405)
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    username = data.get('username', '').strip()
    email = data.get('email', '').strip()
    password = data.get('password', '')

    if not username or not password:
        return JsonResponse({'error': 'Введите имя пользователя и пароль'}, status=400)

    if User.objects.filter(username=username).exists():
        return JsonResponse({'error': 'Имя пользователя уже занято'}, status=400)

    try:
        validate_password(password)
    except ValidationError as exc:
        return JsonResponse({'error': ' '.join(exc.messages)}, status=400)

    user = User.objects.create_user(username=username, email=email, password=password)
    return JsonResponse(token_pair(user), status=201)


@csrf_exempt
def refresh_token_api(request):
    if request.method != 'POST':
        return HttpResponse(status=405)
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    payload = decode_token(data.get('refresh', ''), token_type='refresh')
    if payload is None:
        return JsonResponse({'error': 'Недействительный или истёкший refresh-токен'}, status=401)

    try:
        user = User.objects.get(pk=payload['user_id'])
    except User.DoesNotExist:
        return JsonResponse({'error': 'User not found'}, status=401)

    return JsonResponse({'access': create_access_token(user.pk)})


# ── Профиль ────────────────────────────────────────────────────────────────

@jwt_required
def me_view(request):
    u = request.user
    return JsonResponse({
        'authenticated': True,
        'username': u.username,
        'email': u.email,
        'is_staff': u.is_staff,
    })


@jwt_required
def profile_view(request):
    u = request.user
    count = ProcessingHistory.objects.filter(user=u).count()
    last = ProcessingHistory.objects.filter(user=u).first()
    return JsonResponse({
        'username': u.username,
        'email': u.email,
        'is_staff': u.is_staff,
        'date_joined': u.date_joined.strftime('%d.%m.%Y'),
        'last_login': u.last_login.strftime('%d.%m.%Y %H:%M') if u.last_login else None,
        'processing_count': count,
        'last_processed': last.processed_at.strftime('%d.%m.%Y %H:%M') if last else None,
    })


@csrf_exempt
@jwt_required
def update_profile_api(request):
    if request.method != 'PATCH':
        return HttpResponse(status=405)
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    email = data.get('email', '').strip()
    request.user.email = email
    request.user.save(update_fields=['email'])
    return JsonResponse({'success': True, 'email': email})


@csrf_exempt
@jwt_required
def change_password_api(request):
    if request.method != 'POST':
        return HttpResponse(status=405)
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    old_password = data.get('old_password', '')
    new_password = data.get('new_password', '')

    if not request.user.check_password(old_password):
        return JsonResponse({'error': 'Неверный текущий пароль'}, status=400)

    try:
        validate_password(new_password, request.user)
    except ValidationError as exc:
        return JsonResponse({'error': ' '.join(exc.messages)}, status=400)

    request.user.set_password(new_password)
    request.user.save()
    return JsonResponse({'success': True})


# ── История ────────────────────────────────────────────────────────────────

@jwt_required
def history_view(request):
    records = ProcessingHistory.objects.filter(user=request.user)
    data = [
        {
            'id': r.id,
            'original_filename': r.original_filename,
            'result_filename': r.result_filename,
            'algorithm': r.algorithm,
            'algorithm_name': r.get_algorithm_name(),
            'processed_at': r.processed_at.strftime('%d.%m.%Y %H:%M'),
            'result_url': f'/api/result/{r.result_filename}',
            'upload_url': f'/api/upload/{r.original_filename}',
        }
        for r in records
    ]
    return JsonResponse({'history': data})


# ── Раздача файлов ─────────────────────────────────────────────────────────

def _serve_file(request, directory: Path, filename: str):
    path = directory / Path(filename).name
    if not path.exists():
        return HttpResponse('Not found', status=404)
    return FileResponse(path.open('rb'))


@jwt_required
def serve_result(request, filename):
    return _serve_file(request, RESULT_DIR, filename)


@jwt_required
def serve_upload(request, filename):
    return _serve_file(request, UPLOAD_DIR, filename)


# ── Обработка изображений ──────────────────────────────────────────────────

@csrf_exempt
@jwt_required
def process_image(request):
    if request.method != 'POST':
        return HttpResponse('Method not allowed', status=405)

    image_file = request.FILES.get('image')
    algo = request.POST.get('algorithm', '1')

    if image_file is None:
        return HttpResponse('No image uploaded', status=400)

    filename = Path(image_file.name).name
    input_path = UPLOAD_DIR / filename
    output_path = RESULT_DIR / f'result_{filename}'

    with input_path.open('wb+') as dst:
        for chunk in image_file.chunks():
            dst.write(chunk)

    cpp_program_path = CPP_PROGRAM if CPP_PROGRAM.exists() else CPP_PROGRAM_EXE
    if not cpp_program_path.exists():
        return HttpResponse(f'C++ program not found at: {CPP_PROGRAM}', status=500)

    try:
        subprocess.run(
            [str(cpp_program_path), str(input_path), str(output_path), str(algo)],
            capture_output=True,
            text=True,
            check=True,
        )
    except subprocess.CalledProcessError as exc:
        return HttpResponse(f'C++ program failed: {exc.stderr}', status=500)
    except OSError as exc:
        return HttpResponse(f'C++ program failed: {exc}', status=500)

    if not output_path.exists():
        return HttpResponse(f'Output file was not created at: {output_path}', status=500)

    ProcessingHistory.objects.create(
        user=request.user,
        original_filename=filename,
        result_filename=f'result_{filename}',
        algorithm=int(algo),
    )

    return FileResponse(output_path.open('rb'), content_type='image/png')
