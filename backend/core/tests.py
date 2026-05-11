import json
from datetime import datetime, timedelta, timezone

import jwt
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase

from .auth import create_access_token, create_refresh_token, decode_token
from .models import ProcessingHistory

User = get_user_model()


def auth_header(user):
    return {'HTTP_AUTHORIZATION': f'Bearer {create_access_token(user.pk)}'}


# ── JWT utilities ──────────────────────────────────────────────────────────

class JWTUtilsTest(TestCase):
    def test_access_token_roundtrip(self):
        token = create_access_token(42)
        payload = decode_token(token, 'access')
        self.assertIsNotNone(payload)
        self.assertEqual(payload['user_id'], 42)
        self.assertEqual(payload['type'], 'access')

    def test_refresh_token_roundtrip(self):
        token = create_refresh_token(7)
        payload = decode_token(token, 'refresh')
        self.assertIsNotNone(payload)
        self.assertEqual(payload['user_id'], 7)

    def test_wrong_type_rejected(self):
        token = create_access_token(1)
        self.assertIsNone(decode_token(token, 'refresh'))

    def test_expired_token_rejected(self):
        payload = {
            'user_id': 1,
            'type': 'access',
            'iat': datetime.now(timezone.utc) - timedelta(hours=2),
            'exp': datetime.now(timezone.utc) - timedelta(hours=1),
        }
        token = jwt.encode(payload, settings.SECRET_KEY, algorithm='HS256')
        self.assertIsNone(decode_token(token, 'access'))

    def test_invalid_token_rejected(self):
        self.assertIsNone(decode_token('not.a.token', 'access'))

    def test_wrong_signature_rejected(self):
        token = jwt.encode({'user_id': 1, 'type': 'access'}, 'wrong-secret', algorithm='HS256')
        self.assertIsNone(decode_token(token, 'access'))


# ── Health check ───────────────────────────────────────────────────────────

class HealthCheckTest(TestCase):
    def test_returns_ok(self):
        r = self.client.get('/health')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['status'], 'ok')


# ── Register ───────────────────────────────────────────────────────────────

class RegisterTest(TestCase):
    URL = '/api/auth/register'

    def post(self, data):
        return self.client.post(self.URL, json.dumps(data), content_type='application/json')

    def test_success(self):
        r = self.post({'username': 'alice', 'email': 'a@a.com', 'password': 'StrongPass123!'})
        self.assertEqual(r.status_code, 201)
        body = r.json()
        self.assertIn('access', body)
        self.assertIn('refresh', body)
        self.assertEqual(body['username'], 'alice')

    def test_duplicate_username(self):
        User.objects.create_user(username='bob', password='StrongPass123!')
        r = self.post({'username': 'bob', 'password': 'StrongPass123!'})
        self.assertEqual(r.status_code, 400)

    def test_missing_username(self):
        r = self.post({'password': 'StrongPass123!'})
        self.assertEqual(r.status_code, 400)

    def test_missing_password(self):
        r = self.post({'username': 'carol'})
        self.assertEqual(r.status_code, 400)

    def test_weak_password(self):
        r = self.post({'username': 'dan', 'password': '123'})
        self.assertEqual(r.status_code, 400)

    def test_invalid_json(self):
        r = self.client.post(self.URL, 'bad json', content_type='application/json')
        self.assertEqual(r.status_code, 400)

    def test_get_not_allowed(self):
        self.assertEqual(self.client.get(self.URL).status_code, 405)


# ── Login ──────────────────────────────────────────────────────────────────

class LoginTest(TestCase):
    URL = '/api/auth/login'

    def setUp(self):
        self.user = User.objects.create_user(username='eve', password='StrongPass123!')

    def post(self, data):
        return self.client.post(self.URL, json.dumps(data), content_type='application/json')

    def test_success(self):
        r = self.post({'username': 'eve', 'password': 'StrongPass123!'})
        self.assertEqual(r.status_code, 200)
        self.assertIn('access', r.json())
        self.assertIn('refresh', r.json())

    def test_wrong_password(self):
        r = self.post({'username': 'eve', 'password': 'wrong'})
        self.assertEqual(r.status_code, 401)

    def test_unknown_user(self):
        r = self.post({'username': 'nobody', 'password': 'whatever'})
        self.assertEqual(r.status_code, 401)

    def test_invalid_json(self):
        r = self.client.post(self.URL, 'bad', content_type='application/json')
        self.assertEqual(r.status_code, 400)

    def test_get_not_allowed(self):
        self.assertEqual(self.client.get(self.URL).status_code, 405)


# ── Refresh token ──────────────────────────────────────────────────────────

class RefreshTokenTest(TestCase):
    URL = '/api/auth/refresh'

    def setUp(self):
        self.user = User.objects.create_user(username='frank', password='pass')

    def post(self, data):
        return self.client.post(self.URL, json.dumps(data), content_type='application/json')

    def test_success(self):
        r = self.post({'refresh': create_refresh_token(self.user.pk)})
        self.assertEqual(r.status_code, 200)
        self.assertIn('access', r.json())

    def test_invalid_token(self):
        r = self.post({'refresh': 'bad.token.here'})
        self.assertEqual(r.status_code, 401)

    def test_access_token_as_refresh_rejected(self):
        r = self.post({'refresh': create_access_token(self.user.pk)})
        self.assertEqual(r.status_code, 401)

    def test_nonexistent_user(self):
        r = self.post({'refresh': create_refresh_token(99999)})
        self.assertEqual(r.status_code, 401)


# ── JWT middleware ─────────────────────────────────────────────────────────

class JWTRequiredTest(TestCase):
    PROTECTED = ['/api/me', '/api/profile', '/api/history']

    def test_no_token_returns_401(self):
        for url in self.PROTECTED:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 401)

    def test_invalid_token_returns_401(self):
        for url in self.PROTECTED:
            with self.subTest(url=url):
                r = self.client.get(url, HTTP_AUTHORIZATION='Bearer bad.token')
                self.assertEqual(r.status_code, 401)

    def test_valid_token_grants_access(self):
        user = User.objects.create_user(username='grace', password='pass')
        for url in self.PROTECTED:
            with self.subTest(url=url):
                r = self.client.get(url, **auth_header(user))
                self.assertEqual(r.status_code, 200)


# ── /api/me ────────────────────────────────────────────────────────────────

class MeViewTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='henry', email='h@h.com', password='pass')

    def test_returns_user_info(self):
        r = self.client.get('/api/me', **auth_header(self.user))
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body['username'], 'henry')
        self.assertEqual(body['email'], 'h@h.com')
        self.assertTrue(body['authenticated'])
        self.assertFalse(body['is_staff'])


# ── /api/profile ───────────────────────────────────────────────────────────

class ProfileViewTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='ivy', password='pass')

    def test_returns_profile_fields(self):
        r = self.client.get('/api/profile', **auth_header(self.user))
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body['username'], 'ivy')
        self.assertIn('processing_count', body)
        self.assertIn('date_joined', body)

    def test_counts_history_correctly(self):
        ProcessingHistory.objects.create(
            user=self.user, original_filename='a.png',
            result_filename='result_a.png', algorithm=1,
        )
        ProcessingHistory.objects.create(
            user=self.user, original_filename='b.png',
            result_filename='result_b.png', algorithm=3,
        )
        r = self.client.get('/api/profile', **auth_header(self.user))
        self.assertEqual(r.json()['processing_count'], 2)


# ── /api/profile/update ────────────────────────────────────────────────────

class UpdateProfileTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='jake', email='old@j.com', password='pass')

    def test_update_email(self):
        r = self.client.patch(
            '/api/profile/update',
            json.dumps({'email': 'new@j.com'}),
            content_type='application/json',
            **auth_header(self.user),
        )
        self.assertEqual(r.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, 'new@j.com')

    def test_post_not_allowed(self):
        r = self.client.post('/api/profile/update', **auth_header(self.user))
        self.assertEqual(r.status_code, 405)

    def test_no_auth(self):
        self.assertEqual(self.client.patch('/api/profile/update').status_code, 401)


# ── /api/profile/change-password ──────────────────────────────────────────

class ChangePasswordTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='kate', password='OldPass123!')

    def post(self, data):
        return self.client.post(
            '/api/profile/change-password',
            json.dumps(data),
            content_type='application/json',
            **auth_header(self.user),
        )

    def test_success(self):
        r = self.post({'old_password': 'OldPass123!', 'new_password': 'NewPass456!'})
        self.assertEqual(r.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('NewPass456!'))

    def test_wrong_old_password(self):
        r = self.post({'old_password': 'wrong', 'new_password': 'NewPass456!'})
        self.assertEqual(r.status_code, 400)

    def test_weak_new_password(self):
        r = self.post({'old_password': 'OldPass123!', 'new_password': '123'})
        self.assertEqual(r.status_code, 400)

    def test_no_auth(self):
        self.assertEqual(self.client.post('/api/profile/change-password').status_code, 401)


# ── /api/history ───────────────────────────────────────────────────────────

class HistoryViewTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='leo', password='pass')
        ProcessingHistory.objects.create(
            user=self.user, original_filename='img.png',
            result_filename='result_img.png', algorithm=2,
        )

    def test_returns_history(self):
        r = self.client.get('/api/history', **auth_header(self.user))
        self.assertEqual(r.status_code, 200)
        history = r.json()['history']
        self.assertEqual(len(history), 1)
        entry = history[0]
        self.assertEqual(entry['algorithm_name'], 'Медианный фильтр')
        self.assertIn('result_url', entry)
        self.assertIn('upload_url', entry)

    def test_isolated_by_user(self):
        other = User.objects.create_user(username='other', password='pass')
        r = self.client.get('/api/history', **auth_header(other))
        self.assertEqual(r.json()['history'], [])

    def test_no_auth(self):
        self.assertEqual(self.client.get('/api/history').status_code, 401)


# ── /process ───────────────────────────────────────────────────────────────

class ProcessImageTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='mia', password='pass')

    def test_no_auth_returns_401(self):
        self.assertEqual(self.client.post('/process').status_code, 401)

    def test_get_not_allowed(self):
        r = self.client.get('/process', **auth_header(self.user))
        self.assertEqual(r.status_code, 405)

    def test_no_image_returns_400(self):
        r = self.client.post('/process', {'algorithm': '1'}, **auth_header(self.user))
        self.assertEqual(r.status_code, 400)

    def test_missing_binary_returns_500(self):
        from io import BytesIO
        image = BytesIO(b'\x89PNG\r\n\x1a\n' + b'\x00' * 100)
        image.name = 'test.png'
        r = self.client.post(
            '/process',
            {'image': image, 'algorithm': '1'},
            **auth_header(self.user),
        )
        self.assertEqual(r.status_code, 500)


# ── ProcessingHistory model ────────────────────────────────────────────────

class ProcessingHistoryModelTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='ned', password='pass')

    def test_str(self):
        h = ProcessingHistory.objects.create(
            user=self.user, original_filename='x.png',
            result_filename='result_x.png', algorithm=4,
        )
        self.assertIn('ned', str(h))
        self.assertIn('x.png', str(h))

    def test_get_algorithm_name_known(self):
        h = ProcessingHistory(user=self.user, algorithm=1)
        self.assertEqual(h.get_algorithm_name(), 'Фильтр среднего')

    def test_get_algorithm_name_unknown(self):
        h = ProcessingHistory(user=self.user, algorithm=99)
        self.assertEqual(h.get_algorithm_name(), 'Алгоритм 99')

    def test_ordering_newest_first(self):
        h1 = ProcessingHistory.objects.create(
            user=self.user, original_filename='a.png', result_filename='ra.png', algorithm=1,
        )
        h2 = ProcessingHistory.objects.create(
            user=self.user, original_filename='b.png', result_filename='rb.png', algorithm=2,
        )
        records = list(ProcessingHistory.objects.filter(user=self.user))
        self.assertEqual(records[0].pk, h2.pk)
        self.assertEqual(records[1].pk, h1.pk)
