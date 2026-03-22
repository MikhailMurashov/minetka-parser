# MinETKA Parser

Веб-клон каталога автозапчастей [SuperETKA](https://superetka.com). Парсит данные через WAP-интерфейс сайта и отображает в собственном веб-интерфейсе.

## Возможности

- Поиск автомобиля по VIN-номеру
- Просмотр информации об автомобиле и PR-кодов комплектации
- Навигация по группам и подгруппам запчастей (10 главных групп → подгруппы → детали)
- Просмотр таблицы запчастей с изображениями узлов
- **Точная индикация совместимости запчастей** — парсинг PR-условий из каталога и сверка с PR-кодами конкретного авто (формат `PR:0N4+1JA, 1JC` → логика AND/OR)

## Требования
.
- Python 3.10+
- [uv](https://docs.astral.sh/uv/) (менеджер пакетов)
- Аккаунт на superetka.com

## Установка

```bash
git clone <url>
cd minetka-parser
uv sync
```

## Настройка

Создайте файл `.env` в корне проекта:

```env
SUPERETKA_EMAIL=your-email@example.com
SUPERETKA_PASSWORD=your-password
PRESET_VIN=          # (опционально) VIN по умолчанию для формы
DEBUG=false          # (опционально) включить uvicorn reload
```

## Запуск

```bash
uv run python app/app.py
```

Сервер запустится на `http://localhost:8000`.

## Структура проекта

```
├── app/
│   ├── app.py                  # FastAPI-приложение, маршруты, Jinja2
│   └── superetka_client.py     # HTTP-клиент к WAP-интерфейсу SuperETKA
├── templates/                  # Jinja2-шаблоны
│   ├── base.html
│   ├── index.html
│   ├── vehicle.html
│   ├── main_groups.html
│   ├── sub_groups.html
│   ├── parts.html
│   └── error.html
├── static/style.css
├── api-map.md                  # Карта API SuperETKA
└── pyproject.toml
```

## Стек

- **FastAPI** — веб-фреймворк
- **Jinja2** — шаблонизатор
- **requests** — HTTP-клиент
- **BeautifulSoup4** — парсинг HTML
- **uvicorn** — ASGI-сервер
