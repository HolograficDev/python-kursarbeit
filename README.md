# Курсовая Работа
# Реализация работы с текстом с применением нормальных алгорифмов Маркова

Настольное приложение для работы с текстом при помощи нормальных алгорифмов Маркова.
PyQt6, интерфейс из Qt Designer (`markov_lab/resources/main_window.ui`), стили QSS, анимации Qt,
хранение в SQLite, журналирование, отмена действий, контейнеризация Docker.

## Быстрый старт

```
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-dev.txt
python -m markov_lab
```

## Тесты

```
python -m pytest -q
```

## Docker

```
docker compose up --build
```

Открыть в браузере http://localhost:6080/vnc.html и нажать «Connect».
Данные (база и журнал) хранятся в томе `markov_data`.

Тесты в контейнере:

```
docker compose --profile test run --rm tests
```

## Структура

| Путь | Назначение |
|---|---|
| `markov/core` | алгорифм Маркова, правила, примеры, отмена, проигрыватель шагов |
| `markov/storage` | SQLite: алгоритмы, метки, запуски, события |
| `markov/services.py` | прикладной слой между интерфейсом и данными |
| `markov/gui` | окно PyQt6, стили, анимации, фоновый поток |
| `markov/resources` | `.ui`-файл Qt Designer и шаблон стилей QSS |
| `tests` | автоматические тесты pytest |

Синтаксис правил: `шаблон -> замена`, заключительная подстановка `шаблон ->. замена`,
пустая строка — `ε`, строки с пробелами по краям — в двойных кавычках.
