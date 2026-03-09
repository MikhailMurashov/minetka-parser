# MinETKA Parser

Веб-клон каталога автозапчастей [SuperETKA](https://superetka.com). Парсит данные через WAP-интерфейс сайта и отображает в собственном веб-интерфейсе с переводом названий запчастей на русский язык.

## Возможности

- Поиск автомобиля по VIN-номеру
- Просмотр информации об автомобиле и PR-кодов комплектации
- Навигация по группам и подгруппам запчастей (10 главных групп → подгруппы → детали)
- Просмотр таблицы запчастей с изображениями узлов
- Перевод названий запчастей EN → RU (статический словарь + Google Translate)

## Требования

- Python 3.10+
- [uv](https://docs.astral.sh/uv/) (менеджер пакетов)
- Аккаунт на superetka.com

## Установка

```bash
# Клонировать репозиторий
git clone <url>
cd minetka-parser

# Установить зависимости
uv sync
```

## Настройка

Создайте файл `.env` в корне проекта:

```env
SUPERETKA_EMAIL=your-email@example.com
SUPERETKA_PASSWORD=your-password
PRESET_VIN=                # (опционально) VIN по умолчанию для формы
```

## Запуск

```bash
uv run python app/app.py
```

Сервер запустится на `http://localhost:8000`.

## Структура проекта

```
├── app/                        # Основной пакет приложения
│   ├── app.py                  # FastAPI-приложение, маршруты, Jinja2
│   ├── superetka_client.py     # HTTP-клиент к WAP-интерфейсу SuperETKA
│   └── translator/             # Переводчик EN → RU
│       ├── translator.py       # Словарь + Google Translate + кеш
│       └── static_dict.py      # Статический словарь переводов
├── templates/                  # Jinja2-шаблоны
│   ├── base.html               # Базовый layout
│   ├── index.html              # Главная: форма ввода VIN
│   ├── vehicle.html            # Инфо об авто + PR-коды
│   ├── main_groups.html        # 10 главных групп
│   ├── sub_groups.html         # Подгруппы
│   └── parts.html              # Таблица запчастей
├── static/
│   └── style.css
├── api-map.md                  # Карта API SuperETKA
└── pyproject.toml
```

## Стек

- **FastAPI** — веб-фреймворк
- **Jinja2** — шаблонизатор
- **requests** — HTTP-клиент
- **BeautifulSoup4** — парсинг HTML
- **deep-translator** — перевод названий запчастей (Google Translate)
- **uvicorn** — ASGI-сервер
