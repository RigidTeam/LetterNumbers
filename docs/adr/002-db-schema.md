# ADR-002: Схема реляционной базы данных SQLite

* Статус: Принято
* Связанная задача: #4

## Контекст

Приложение должно сохранять вычисления, цепочки операций над итоговым числом и словарь всех встреченных слов, чтобы во 2-м спринте строить SQL-выборки, искать слова с одинаковым весом и считать статистику.

## Решение

В SQLite через SQLAlchemy создаются три нормализованные таблицы со связями `FOREIGN KEY` (при каждом подключении включается `PRAGMA foreign_keys=ON`):

1. `words` (`id`, `word` UNIQUE, `weight`, `length`, `count`, `created_at`) хранит уникальные русские слова и счетчик их встречаемости.
2. `calculations` (`id`, `parent_id` FK на `calculations.id`, `expression`, `breakdown`, `result_value`, `result_numeric`, `operation_type`, `created_at`) хранит историю вычислений и последующие операции над итоговым числом.
3. `calculation_words` (`id`, `calculation_id` FK на `calculations.id`, `word_id` FK на `words.id`, `position`) связывает вычисление с входящими в него словами с сохранением порядка.

Файл локальной БД хранится в `letnum_db/letnum.db` (исключен из Git через `.gitignore`), путь переопределяется переменной окружения `DATABASE_URL`.

## Дополнение (ADR-003)

Добавлена таблица `users` (`id`, `username` UNIQUE, `password_hash`, `created_at`), а в `calculations` колонка
`user_id` (FK на `users.id`, `ON DELETE CASCADE`), чтобы у каждого пользователя была своя история. Подробности в [ADR-003](003-auth-and-ingest.md).

## Технические нюансы

Встроенная функция `LOWER()` в SQLite не обрабатывает кириллицу. Поэтому все слова приводятся к нижнему регистру (`word.strip().lower()`) на стороне Python до записи и поиска в БД.
