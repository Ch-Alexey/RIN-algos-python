# RIN-algos

Веб-сервис шумоподавления изображений с пятью алгоритмами обработки, реализованными на C++. Включает систему авторизации через JWT, личный кабинет и историю обработок для каждого пользователя.

---

## Стек технологий

| Уровень | Технология |
|---|---|
| Алгоритмы | C++17 (STB image, собственная реализация) |
| Backend | Python 3.12, Django 5.2, Gunicorn |
| Авторизация | JWT (PyJWT) — access + refresh токены |
| База данных | SQLite (через Django ORM) |
| Статика | Nginx (раздача Django admin static через shared volume) |
| Frontend | Vanilla HTML/CSS/JavaScript |
| Веб-сервер | Nginx 1.27 |
| Оркестрация | Docker Compose |

---

## Алгоритмы шумоподавления

| # | Название | Описание |
|---|---|---|
| 1 | Фильтр среднего | Усреднение пикселей в окне 3×3 |
| 2 | Медианный фильтр | Медиана значений в окне 3×3 |
| 3 | Размытие по Гауссу | Взвешенное среднее с гауссовым ядром, σ=1.5 |
| 4 | Нелокальный NLM | Взвешенное среднее по похожим патчам 7×7 |
| 5 | ApproxiP2EPEN | Авторский алгоритм аппроксимации (полином + экспонента) |

---

## Структура проекта

```
.
├── backend/
│   ├── config/                  # Django-настройки, urls, wsgi
│   ├── core/
│   │   ├── migrations/          # Миграции БД
│   │   ├── templates/core/      # HTML-шаблоны (Django admin auth)
│   │   ├── admin.py             # Регистрация моделей в админке
│   │   ├── auth.py              # JWT-утилиты и декоратор @jwt_required
│   │   ├── models.py            # ProcessingHistory
│   │   ├── urls.py              # Маршруты API
│   │   └── views.py             # Все view-функции
│   ├── libraries/               # stb_image.h, stb_image_write.h
│   ├── data/                    # SQLite (монтируется в Docker)
│   ├── uploads/                 # Загруженные изображения
│   ├── results/                 # Результаты обработки
│   ├── approxymationDenoiseALG2025.cpp
│   ├── Dockerfile
│   ├── entrypoint.sh            # migrate → collectstatic → gunicorn
│   ├── manage.py
│   └── requirements.txt
├── frontend/
│   ├── css/                     # Стили (header.css, body.css)
│   ├── img/                     # Изображения и иконки
│   ├── index.html               # Главная страница + модальные окна auth
│   ├── cabinet.html             # Личный кабинет
│   ├── login.html               # Страница входа (статическая)
│   └── register.html            # Страница регистрации (статическая)
├── gateway/
│   ├── nginx.conf               # Конфигурация Nginx (proxy + static)
│   └── Dockerfile               # Контекст: корень проекта (копирует frontend/)
├── docker-compose.yml
├── .gitignore
└── README.md
```

---

## Быстрый старт

### Требования

- Docker ≥ 24
- Docker Compose ≥ 2

### Запуск

```bash
git clone <repo-url>
cd RIN-algos-python

cp .env.example .env
# Открыть .env и задать DJANGO_SECRET_KEY

docker compose up --build
```

Сайт доступен по адресу: **http://localhost:8080**

### Создание суперпользователя (Django admin)

```bash
docker exec -it rin-algos-backend python manage.py createsuperuser
```

Админ-панель: **http://localhost:8080/admin/**

### Применение миграций вручную

Миграции запускаются автоматически при старте контейнера через `entrypoint.sh`. При необходимости запустить вручную:

```bash
docker exec -it rin-algos-backend python manage.py migrate
```

---

## Тестирование

Тесты запускаются без Docker, напрямую через Django.

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

DJANGO_SECRET_KEY=test-key DJANGO_DEBUG=True ALLOWED_HOSTS=localhost \
  python manage.py test --verbosity=2
```

CI запускается автоматически при каждом пуше в `main` и при открытии Pull Request (GitHub Actions). Помимо тестов, CI проверяет сборку обоих Docker-образов.

---

## API

Полная документация — в файле [DOCS.md](DOCS.md).

Краткая сводка эндпоинтов:

| Метод | URL | Описание |
|---|---|---|
| `POST` | `/api/auth/login` | Вход |
| `POST` | `/api/auth/register` | Регистрация |
| `POST` | `/api/auth/refresh` | Обновление access-токена |
| `GET` | `/api/me` | Текущий пользователь |
| `GET` | `/api/profile` | Профиль + статистика |
| `PATCH` | `/api/profile/update` | Обновить email |
| `POST` | `/api/profile/change-password` | Сменить пароль |
| `GET` | `/api/history` | История обработок |
| `POST` | `/process` | Обработать изображение |

---

## Лицензия

MIT
