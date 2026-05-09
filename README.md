# RIN-algos-python

Проект разделен на:

- `backend` - классическое Django-приложение с API (`/health`, `/process`)
- `frontend` - исходный фронтенд (HTML/CSS/изображения) на Nginx

## Запуск через Docker Compose

```bash
docker compose up --build
```

После запуска фронтенд доступен по адресу:

- `http://localhost:8080`

## Структура

- `backend/Dockerfile` - сборка Django + компиляция C++ алгоритма в Linux-бинарник
- `frontend/Dockerfile` - сборка Nginx со статикой фронтенда
- `docker-compose.yml` - общий запуск frontend + backend
