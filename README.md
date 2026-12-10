# Delivery

Django-проект на Python 3.12 и Poetry.

## Локальный запуск

Выполните из корня проекта:

```bash
poetry install
poetry run python src/manage.py migrate
poetry run python src/manage.py runserver
```

Откройте http://127.0.0.1:8000/.

## Проверки кода

```bash
poetry install
make hooks  # подключить pre-commit после клонирования
make check  # запустить все проверки
make format # исправить замечания Ruff и отформатировать код Black
```

Ruff проверяет код и порядок импортов, Black проверяет форматирование,
mypy проверяет типы с учётом Django, а Bandit ищет проблемы безопасности.
Radon выводит отчёт о цикломатической сложности. Для него порог не задан.
