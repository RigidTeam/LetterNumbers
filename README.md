# LetterNumbers («Буквоцифры»)

Учебный Scrum-проект. Программа переводит буквы русских слов в их порядковые номера в алфавите из 33 букв (включая `Ё = 7`), складывает их в число, выполняет операции между словами и над итоговым числом, сохраняет историю в SQLite и строит аналитику.

## Стек

* Бэкенд и API: Python, FastAPI, Pydantic (документация OpenAPI в `/docs`)
* Интерфейс и графики: Streamlit (`httpx`)
* База данных: SQLite и SQLAlchemy
* Аутентификация: JWT (PyJWT), пароли хранятся в виде PBKDF2-хешей

Архитектурные решения описаны в [docs/adr/001-tech-stack.md](docs/adr/001-tech-stack.md), [docs/adr/002-db-schema.md](docs/adr/002-db-schema.md) и [docs/adr/003-auth-and-ingest.md](docs/adr/003-auth-and-ingest.md).

UML-диаграммы: [диаграмма классов](docs/uml/class-diagram.svg) и [диаграмма прецедентов](docs/uml/use-case-diagram.svg) (исходники в `docs/uml/`).

## Структура репозитория

* `letnum_back/`: API, версионируемые моки (`app/mocks/v1.py`), бизнес-логика, работа с БД и тесты
* `letnum_front/`: веб-интерфейс на Streamlit и HTTP-клиент
* `letnum_db/`: директория для локального файла SQLite (`letnum.db`)
* `docs/adr/`: архитектурные решения (ADR)
* `docs/openapi.json`: выгрузка OpenAPI-схемы

## Локальный запуск

1. Создайте виртуальное окружение и установите зависимости:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1   # Linux/macOS: source .venv/bin/activate
   pip install -r letnum_back/requirements.txt -r letnum_front/requirements.txt
   ```
   Если PowerShell блокирует `Activate.ps1`, бинарники можно вызывать напрямую: `.venv\Scripts\pip.exe`, `.venv\Scripts\uvicorn.exe`, `.venv\Scripts\streamlit.exe`.
2. Запустите бэкенд (Swagger доступен по адресу `http://127.0.0.1:8000/docs`):
   ```powershell
   cd letnum_back
   uvicorn app.main:app --reload
   ```
   Для запуска интерфейса без БД и ядра можно включить v1-моки: `$env:USE_MOCKS="true"; uvicorn app.main:app --reload`.
3. В другом терминале запустите интерфейс (`http://localhost:8501`):
   ```powershell
   streamlit run letnum_front/app.py
   ```
4. Запуск тестов:
   ```powershell
   cd letnum_back
   python -m pytest -v
   ```

## Вход в систему и загрузка слов

* При первом запуске откройте интерфейс и зарегистрируйтесь на вкладке «Регистрация». История вычислений у каждого пользователя своя.
* Токены подписываются ключом из переменной окружения `SECRET_KEY` (в PowerShell: `$env:SECRET_KEY="любая-длинная-строка"` перед запуском `uvicorn`).
  Если её не задать, ключ генерируется при каждом запуске сервера, и после перезапуска нужно входить заново.
  Срок жизни токена задаётся `ACCESS_TOKEN_EXPIRE_MINUTES` (по умолчанию 60).
* Вкладка «Загрузка данных» принимает `.txt` / `.csv` или вставленный текст: слова очищаются, получают вес и пакетно записываются в таблицу `words`.
* Если у вас остался файл `letnum_db/letnum.db` от прошлой версии, он обновится сам. Старые вычисления в истории пользователей не покажутся.
