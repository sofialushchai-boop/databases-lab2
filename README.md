
# Лабораторна робота №2 з дисципліни «Бази даних»

**Тема:** Об'єктно-реляційне відображення, індексація та тригери PostgreSQL
**Виконала:** Трішина Наталія, група КВ-41
**Варіант ЛР2:** 20 (індекси GIN і BRIN, тригер AFTER INSERT, UPDATE)
**Предметна область:** «Музичний фестиваль» (база з ЛР1 і застосунок з РГР)
**Звіт у Google Docs:** ПОСИЛАННЯ_НА_ЗВІТ
**Репозиторій РГР:** ПОСИЛАННЯ_НА_РГР

## Короткий опис завдання

1. **ORM.** Компонент Model консольного застосунку з РГР переписано на SQLAlchemy 2.x
   (`orm_models.py`, `model.py`). Назви методів, параметри, повернені значення і повідомлення
   про помилки ті самі, тому `view.py`, `controller.py` і `main.py` взято з РГР без змін.
   Пакетна генерація даних, як і раніше, виконується одним SQL-запитом PostgreSQL.
2. **Індекси.** Досліджено GIN (повнотекстовий пошук за назвою виконавця, індекс за виразом
   `to_tsvector('simple', name)`) і BRIN (діапазон гонорарів виступів) на таблицях з понад
   100 000 записів, плани `EXPLAIN (ANALYZE, BUFFERS)` до і після: `sql/10_indexes.sql`.
3. **Тригер.** `trg_lineups_headliner` (AFTER INSERT OR UPDATE на `lineups`) перевіряє, що гонорар
   хедлайнера не менший за середній гонорар звичайних виступів фестивалю, за потреби знімає
   ознаку хедлайнера і веде журнал `lineup_log`: `sql/20_trigger.sql`, перевірка у
   `sql/21_trigger_tests.sql`.

## Структура

```
festival_lab2/
├── main.py              точка запуску (без змін з РГР)
├── view.py              View (без змін з РГР)
├── controller.py        Controller (без змін з РГР)
├── db.py                підключення через SQLAlchemy (engine, фабрика сесій)
├── orm_models.py        ORM-класи Organizer, Festival, Artist, Lineup
├── model.py             Model на SQLAlchemy ORM
├── compare_with_rgr.py  порівняння результатів ORM-версії та SQL-версії з РГР
├── rgr_version/         SQL-версія Model з РГР (db.py, model.py) - лише для порівняння
├── requirements.txt
├── .env.example
├── sql/
│   ├── 10_indexes.sql        індекси GIN і BRIN, запити EXPLAIN (ANALYZE, BUFFERS)
│   ├── 20_trigger.sql        журнал lineup_log, тригерна функція і тригер
│   └── 21_trigger_tests.sql  приклади перевірки тригера
└── report/              звіт у форматі PDF
```

## Залежності

- Python 3.12 або новіший (перевірено на 3.14.11)
- PostgreSQL з базою `festival` з ЛР1/РГР
- SQLAlchemy 2.x, psycopg 3, python-dotenv (див. `requirements.txt`)

## Запуск

1. Встановити залежності:
   ```
   pip install -r requirements.txt
   ```
2. Скопіювати `.env.example` у файл `.env` і вписати пароль користувача PostgreSQL.
   Файл `.env` у репозиторій не додається.
3. Запустити програму:
   ```
   python main.py
   ```
4. Порівняти з версією РГР:
   ```
   python compare_with_rgr.py
   ```
5. SQL-скрипти з папки `sql` виконуються в pgAdmin 4 (Query Tool) по кроках, як описано в коментарях.
