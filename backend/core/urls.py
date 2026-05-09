from django.urls import path

from . import views

urlpatterns = [
    # Служебные
    path("", views.home, name="home"),
    path("health", views.health_check, name="health"),

    # JWT аутентификация
    path("api/auth/login", views.login_api, name="auth_login"),
    path("api/auth/register", views.register_api, name="auth_register"),
    path("api/auth/refresh", views.refresh_token_api, name="auth_refresh"),

    # Профиль пользователя
    path("api/me", views.me_view, name="me"),
    path("api/profile", views.profile_view, name="profile"),
    path("api/profile/update", views.update_profile_api, name="profile_update"),
    path("api/profile/change-password", views.change_password_api, name="change_password"),

    # История и файлы
    path("api/history", views.history_view, name="history"),
    path("api/result/<str:filename>", views.serve_result, name="serve_result"),
    path("api/upload/<str:filename>", views.serve_upload, name="serve_upload"),

    # Обработка изображений
    path("process", views.process_image, name="process"),
]
