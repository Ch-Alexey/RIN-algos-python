from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from django.conf import settings
from django.contrib.auth import get_user_model
from django.http import JsonResponse

User = get_user_model()

ACCESS_TOKEN_LIFETIME = timedelta(hours=1)
REFRESH_TOKEN_LIFETIME = timedelta(days=7)


def _make_token(user_id: int, token_type: str, lifetime: timedelta) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        'user_id': user_id,
        'type': token_type,
        'iat': now,
        'exp': now + lifetime,
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm='HS256')


def create_access_token(user_id: int) -> str:
    return _make_token(user_id, 'access', ACCESS_TOKEN_LIFETIME)


def create_refresh_token(user_id: int) -> str:
    return _make_token(user_id, 'refresh', REFRESH_TOKEN_LIFETIME)


def decode_token(token: str, token_type: str = 'access'):
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=['HS256'])
        if payload.get('type') != token_type:
            return None
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def get_user_from_request(request):
    auth = request.headers.get('Authorization', '')
    if not auth.startswith('Bearer '):
        return None
    payload = decode_token(auth[7:])
    if not payload:
        return None
    try:
        return User.objects.get(pk=payload['user_id'])
    except User.DoesNotExist:
        return None


def jwt_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        user = get_user_from_request(request)
        if user is None:
            return JsonResponse({'error': 'Authentication required'}, status=401)
        request.user = user
        return view_func(request, *args, **kwargs)
    return wrapper


def token_pair(user) -> dict:
    return {
        'access': create_access_token(user.pk),
        'refresh': create_refresh_token(user.pk),
        'username': user.username,
    }
