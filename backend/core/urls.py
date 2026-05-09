from django.urls import path

from .views import health_check, home, process_image

urlpatterns = [
    path("", home, name="home"),
    path("health", health_check, name="health"),
    path("process", process_image, name="process"),
]
