"""Model: уся робота з базою даних (SQL-запити)."""
import psycopg
from psycopg import errors, sql

from db import get_connection

# Таблиці бази і їхні стовпці (крім id, бо id база створює сама).
# Другий елемент - тип значення, за ним Controller перевіряє введення.
TABLES = {
    "organizers": [("company_name", "text"), ("contact_email", "text")],
    "festivals": [("title", "text"), ("city", "text"), ("event_date", "date"),
                  ("organizer_id", "int")],
    "artists": [("name", "text"), ("genre", "text"), ("country", "text")],
    "lineups": [("festival_id", "int"), ("artist_id", "int"), ("stage_name", "text"),
                ("fee_amount", "money"), ("is_headliner", "bool")],
}

# Зрозумілі повідомлення для обмежень бази (за назвою обмеження)
CONSTRAINT_MESSAGES = {
    "organizers_contact_email_key": "Організатор з такою електронною поштою вже існує.",
    "uq_lineup_festival_artist": "Цей виконавець уже є в програмі цього фестивалю.",
    "lineups_fee_amount_check": "Гонорар не може бути від'ємним.",
    "festivals_organizer_id_fkey": "Організатора з таким id не існує.",
    "lineups_festival_id_fkey": "Фестивалю з таким id не існує.",
    "lineups_artist_id_fkey": "Виконавця з таким id не існує.",
}
# Що не дає видалити запис (ON DELETE RESTRICT)
DELETE_MESSAGES = {
    "festivals_organizer_id_fkey": "Не можна видалити організатора: у нього є фестивалі. "
                                   "Спочатку видаліть або передайте іншому організатору його фестивалі.",
    "lineups_artist_id_fkey": "Не можна видалити виконавця: він є в програмі фестивалю. "
                              "Спочатку видаліть його виступи.",
}
# Які записи база видаляє автоматично разом з батьківським (ON DELETE CASCADE)
CASCADE_CHILDREN = {"festivals": ("lineups", "festival_id")}

# ---------- SQL для генерації випадкових даних ----------
# Дані створює сама PostgreSQL: generate_series дає n рядків, random() - випадкові значення.
GENERATE_SQL = {
    # Організатори: пошта унікальна завдяки номеру рядка g та випадковому шматку md5
    "organizers": """
        INSERT INTO organizers (company_name, contact_email)
        SELECT
            (ARRAY['Sound', 'Music', 'Live', 'Stage', 'Beat', 'Wave', 'Star', 'Fest'])[1 + floor(random() * 8)::int]
                || ' ' ||
            (ARRAY['Agency', 'Events', 'Group', 'Production', 'Company', 'Team'])[1 + floor(random() * 6)::int]
                || ' ' || g,
            'org' || g || '_' || substr(md5(random()::text), 1, 8) || '@'
                || (ARRAY['gmail.com', 'ukr.net', 'music.ua', 'events.com'])[1 + floor(random() * 4)::int]
        FROM generate_series(1, %(n)s) AS g
    """,
    # Фестивалі: organizer_id береться випадково з уже наявних організаторів
    "festivals": """
        INSERT INTO festivals (title, city, event_date, organizer_id)
        SELECT
            (ARRAY['Summer', 'Autumn', 'Winter', 'Spring', 'Night', 'Sun', 'Sea', 'Rock'])[1 + floor(random() * 8)::int]
                || ' ' ||
            (ARRAY['Sound', 'Beats', 'Fest', 'Vibes', 'Days', 'Music'])[1 + floor(random() * 6)::int]
                || ' ' || g,
            (ARRAY['Київ', 'Львів', 'Одеса', 'Дніпро', 'Харків', 'Ужгород', 'Луцьк', 'Полтава'])[1 + floor(random() * 8)::int],
            DATE '2020-01-01' + floor(random() * 2557)::int,
            ids.arr[1 + floor(random() * array_length(ids.arr, 1))::int]
        FROM generate_series(1, %(n)s) AS g,
             (SELECT array_agg(id) AS arr FROM organizers) AS ids
    """,
    "artists": """
        INSERT INTO artists (name, genre, country)
        SELECT
            (ARRAY['Blue', 'Red', 'Wild', 'Silent', 'Golden', 'Dark', 'Neon', 'Little'])[1 + floor(random() * 8)::int]
                || ' ' ||
            (ARRAY['Foxes', 'Birds', 'Lights', 'Rivers', 'Waves', 'Hearts', 'Stones'])[1 + floor(random() * 7)::int]
                || ' ' || g,
            (ARRAY['Rock', 'Pop', 'Jazz', 'Indie', 'Electronic', 'Folk', 'Hip-hop', 'Metal'])[1 + floor(random() * 8)::int],
            (ARRAY['Україна', 'Польща', 'США', 'Велика Британія', 'Німеччина', 'Франція'])[1 + floor(random() * 6)::int]
        FROM generate_series(1, %(n)s) AS g
    """,
    # Виступи: випадкова пара (фестиваль, артист) з наявних.
    # Якщо така пара вже є, ON CONFLICT DO NOTHING просто пропускає її (правило UNIQUE).
    "lineups": """
        INSERT INTO lineups (festival_id, artist_id, stage_name, fee_amount, is_headliner)
        SELECT
            f.arr[1 + floor(random() * array_length(f.arr, 1))::int],
            a.arr[1 + floor(random() * array_length(a.arr, 1))::int],
            (ARRAY['Main Stage', 'Club Stage', 'Open Air', 'Jazz Hall', 'Arena Stage'])[1 + floor(random() * 5)::int],
            round((1000 + random() * 499000)::numeric, 2),
            random() < 0.2
        FROM generate_series(1, %(n)s) AS g,
             (SELECT array_agg(id) AS arr FROM festivals) AS f,
             (SELECT array_agg(id) AS arr FROM artists) AS a
        ON CONFLICT (festival_id, artist_id) DO NOTHING
    """,
}
# ---------- пошукові запити ----------
# Значення фільтрів передаються параметрами %(...)s, а не вписуються в текст запиту.
SEARCH_SQL = {
    # 1. Виступи: жанр виконавця (LIKE), діапазон гонорару, хедлайнер (True/False)
    "lineups_by_genre": """
        SELECT f.title AS festival, a.name AS artist, a.genre,
               l.stage_name, l.fee_amount, l.is_headliner
        FROM lineups l
        JOIN artists a ON a.id = l.artist_id
        JOIN festivals f ON f.id = l.festival_id
        WHERE a.genre ILIKE %(genre)s
          AND l.fee_amount BETWEEN %(fee_min)s AND %(fee_max)s
          AND l.is_headliner = %(headliner)s
        ORDER BY l.fee_amount DESC
        LIMIT 20
    """,
    # 2. Фестивалі: місто (LIKE), діапазон дат, кількість виступів (GROUP BY + HAVING)
    "festivals_by_city": """
        SELECT f.title AS festival, f.city, f.event_date, o.company_name AS organizer,
               COUNT(l.id) AS performances, SUM(l.fee_amount) AS total_fees
        FROM festivals f
        JOIN organizers o ON o.id = f.organizer_id
        JOIN lineups l ON l.festival_id = f.id
        WHERE f.city ILIKE %(city)s
          AND f.event_date BETWEEN %(date_from)s AND %(date_to)s
        GROUP BY f.id, f.title, f.city, f.event_date, o.company_name
        HAVING COUNT(l.id) >= %(min_count)s
        ORDER BY total_fees DESC
        LIMIT 20
    """,
    # 3. Організатори: назва (LIKE), діапазон дат, лише хедлайнери або ні - скільки витрачено на гонорари
    "organizers_spending": """
        SELECT o.company_name AS organizer,
               COUNT(DISTINCT f.id) AS festivals,
               COUNT(l.id) AS performances,
               SUM(l.fee_amount) AS total_fees,
               ROUND(AVG(l.fee_amount), 2) AS avg_fee
        FROM organizers o
        JOIN festivals f ON f.organizer_id = o.id
        JOIN lineups l ON l.festival_id = f.id
        WHERE o.company_name ILIKE %(name)s
          AND f.event_date BETWEEN %(date_from)s AND %(date_to)s
          AND l.is_headliner = %(headliner)s
        GROUP BY o.id, o.company_name
        ORDER BY total_fees DESC
        LIMIT 20
    """,
}

# Яка таблиця має бути заповнена, перш ніж генерувати цю (через зовнішні ключі)
GENERATE_NEEDS = {"festivals": ["organizers"], "lineups": ["festivals", "artists"]}


class ModelError(Exception):
    """Помилка бази даних, перекладена зрозумілою мовою."""


class Model:
    def __init__(self):
        self.conn = get_connection()
        # кожна команда одразу зберігається в базі
        self.conn.autocommit = True

    def close(self):
        self.conn.close()

    # ---------- перегляд ----------
    def count(self, table):
        query = sql.SQL("SELECT COUNT(*) FROM {}").format(sql.Identifier(table))
        with self.conn.cursor() as cur:
            cur.execute(query)
            return cur.fetchone()[0]

    def get_all(self, table, limit):
        query = sql.SQL("SELECT * FROM {} ORDER BY id LIMIT %s").format(sql.Identifier(table))
        with self.conn.cursor() as cur:
            cur.execute(query, (limit,))
            columns = [col.name for col in cur.description]
            rows = cur.fetchall()
        return columns, rows

    def get_by_id(self, table, record_id):
        query = sql.SQL("SELECT * FROM {} WHERE id = %s").format(sql.Identifier(table))
        with self.conn.cursor() as cur:
            cur.execute(query, (record_id,))
            row = cur.fetchone()
            if row is None:
                return None
            columns = [col.name for col in cur.description]
        return dict(zip(columns, row))

    # ---------- додавання, зміна, видалення ----------
    def add(self, table, values):
        """values - словник {стовпець: значення}. Повертає id нового запису."""
        query = sql.SQL("INSERT INTO {} ({}) VALUES ({}) RETURNING id").format(
            sql.Identifier(table),
            sql.SQL(", ").join(sql.Identifier(c) for c in values),
            sql.SQL(", ").join(sql.Placeholder() for _ in values),
        )
        cur = self._execute(query, list(values.values()))
        return cur.fetchone()[0]

    def update(self, table, record_id, values):
        """Змінює вказані стовпці запису. Повертає True, якщо запис знайдено."""
        query = sql.SQL("UPDATE {} SET {} WHERE id = %s").format(
            sql.Identifier(table),
            sql.SQL(", ").join(sql.SQL("{} = %s").format(sql.Identifier(c)) for c in values),
        )
        cur = self._execute(query, list(values.values()) + [record_id])
        return cur.rowcount > 0

    def delete(self, table, record_id):
        """Повертає (чи видалено запис, скільки залежних записів база видалила каскадно)."""
        children = 0
        if table in CASCADE_CHILDREN:
            child_table, child_column = CASCADE_CHILDREN[table]
            query = sql.SQL("SELECT COUNT(*) FROM {} WHERE {} = %s").format(
                sql.Identifier(child_table), sql.Identifier(child_column))
            children = self._execute(query, [record_id]).fetchone()[0]
        query = sql.SQL("DELETE FROM {} WHERE id = %s").format(sql.Identifier(table))
        cur = self._execute(query, [record_id], deleting=True)
        return cur.rowcount > 0, children

    # ---------- генерація ----------
    def generate(self, table, n):
        """Генерує n випадкових записів. Повертає скільки рядків реально додано."""
        for parent in GENERATE_NEEDS.get(table, []):
            if self.count(parent) == 0:
                raise ModelError(f"Спочатку додайте записи в таблицю {parent}.")
        cur = self._execute(GENERATE_SQL[table], {"n": n})
        return cur.rowcount

    # ---------- пошук ----------
    def search(self, name, params):
        """Виконує пошуковий запит name з параметрами params. Повертає (стовпці, рядки)."""
        cur = self._execute(SEARCH_SQL[name], params)
        columns = [col.name for col in cur.description]
        return columns, cur.fetchall()

    # ---------- виконання запиту з перехопленням помилок ----------
    def _execute(self, query, params, deleting=False):
        try:
            cur = self.conn.cursor()
            cur.execute(query, params)
            return cur
        except errors.ForeignKeyViolation as e:
            name = e.diag.constraint_name
            if deleting:
                raise ModelError(DELETE_MESSAGES.get(name, "Не можна видалити: є пов'язані записи."))
            raise ModelError(CONSTRAINT_MESSAGES.get(name, "Пов'язаного запису не існує."))
        except (errors.UniqueViolation, errors.CheckViolation) as e:
            raise ModelError(CONSTRAINT_MESSAGES.get(e.diag.constraint_name,
                                                     "Дані порушують правила бази даних."))
        except errors.NotNullViolation:
            raise ModelError("Обов'язкове поле не заповнено.")
        except errors.StringDataRightTruncation:
            raise ModelError("Текст задовгий для цього поля.")
        except errors.NumericValueOutOfRange:
            raise ModelError("Число завелике для цього поля.")
        except psycopg.Error:
            raise ModelError("Помилка бази даних. Перевірте введені дані.")
