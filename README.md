# Delivery

Django-проект на Python 3.12 и Poetry.

## Локальный запуск

В корневом `.env` задайте `POSTGRES_PASSWORD` и `RABBITMQ_PASSWORD` на отдельных
строках. Для RabbitMQ используйте случайную строку из латинских букв и цифр,
поскольку пароль входит в адрес брокера. Сохраните пароли для повторных запусков.
Выполните из корня проекта:

```bash
docker compose up
```

Откройте Swagger UI http://127.0.0.1:8000/api/docs/.
Схема OpenAPI доступна по адресу http://127.0.0.1:8000/api/schema/.
После изменения зависимостей пересоберите образ командой `docker compose up --build`.

## Помощник по доставке

Добавьте `OPENAI_API_KEY` в корневой `.env` и выполните `docker compose up -d web`.
При запуске `docker compose up` сервис `index_rules` загружает правила в Qdrant
и завершает работу. Для первой загрузки модели нужен интернет.
После правки правил можно обновить индекс вручную.

```bash
docker compose exec web poetry run python -m src.support.search
```

Для запроса отправьте `{"question":"Можно ли отправить ноутбук?"}` методом
`POST` на `/api/support/questions/` с заголовком `Content-Type: application/json`.
Вопрос и подходящие фрагменты правил отправляются в OpenAI.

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

## Автотесты

Из корня проекта с настроенным `.env` выполните:

```bash
poetry install
docker compose up -d --wait db
make test      # быстрые проверки
make test-all  # все проверки, включая интеграционные
```

Django создаёт отдельную базу PostgreSQL `test_delivery`, применяет миграции
и удаляет её после прогона. Для запуска одного файла используйте, например,
`poetry run pytest tests/test_catalog.py -v`.

Полный прогон запускает временные RabbitMQ, Redis и Qdrant через
`tests/compose.yaml` на свободных локальных портах. Воркер Celery работает
в отдельном потоке. После тестов pytest удаляет временные контейнеры и их тома.
Для запуска только этой группы выполните `poetry run pytest -m integration -v`.

При первом полном запуске нужен интернет для загрузки образов и модели
multilingual-e5-small в локальный кэш Hugging Face. Запросы к OpenAI и источнику
курса валют подменяются во всех тестах. Ключ OpenAI для тестов не нужен.
