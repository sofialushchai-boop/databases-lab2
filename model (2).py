"""Model (ЛР2): уся робота з базою даних через SQLAlchemy ORM.
Назви методів, параметри, повернені значення й повідомлення про помилки такі самі,
як у версії з РГР, тому View і Controller працюють без жодних змін."""
from psycopg import errors
from sqlalchemy import distinct, func, select, text
from sqlalchemy.exc import DBAPIError, OperationalError, SQLAlchemyError

from db import get_engine, get_session_factory
from orm_models import Artist, Festival, Lineup, Organizer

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

# Назва таблиці -> ORM-клас
MODELS = {"organizers": Organizer, "festivals": Festival, "artists": Artist, "lineups": Lineup}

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

# Пакетна генерація залишається SQL-операцією PostgreSQL (як вимагає завдання ЛР2).
# Відмінність від РГР лише в позначенні параметра: :n замість %(n)s (так пише text()).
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
        FROM generate_series(1, :n) AS g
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
        FROM generate_series(1, :n) AS g,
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
        FROM generate_series(1, :n) AS g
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
        FROM generate_series(1, :n) AS g,
             (SELECT array_agg(id) AS arr FROM festivals) AS f,
             (SELECT array_agg(id) AS arr FROM artists) AS a
        ON CONFLICT (festival_id, artist_id) DO NOTHING
    """,
}
# Яка таблиця має бути заповнена, перш ніж генерувати цю (через зовнішні ключі)
GENERATE_NEEDS = {"festivals": ["organizers"], "lineups": ["festivals", "artists"]}


# ---------- пошукові запити, записані через ORM (select) ----------
def search_lineups_by_genre(p):
    """1. Виступи: жанр виконавця (LIKE), діапазон гонорару, хедлайнер (True/False)."""
    return (
        select(Festival.title.label("festival"), Artist.name.label("artist"), Artist.genre,
               Lineup.stage_name, Lineup.fee_amount, Lineup.is_headliner)
        .select_from(Lineup)
        .join(Lineup.artist)
        .join(Lineup.festival)
        .where(Artist.genre.ilike(p["genre"]),
               Lineup.fee_amount.between(p["fee_min"], p["fee_max"]),
               Lineup.is_headliner == p["headliner"])
        .order_by(Lineup.fee_amount.desc())
        .limit(20)
    )


def search_festivals_by_city(p):
    """2. Фестивалі: місто (LIKE), діапазон дат, кількість виступів (GROUP BY + HAVING)."""
    performances = func.count(Lineup.id)
    total_fees = func.sum(Lineup.fee_amount)
    return (
        select(Festival.title.label("festival"), Festival.city, Festival.event_date,
               Organizer.company_name.label("organizer"),
               performances.label("performances"), total_fees.label("total_fees"))
        .select_from(Festival)
        .join(Festival.organizer)
        .join(Festival.lineups)
        .where(Festival.city.ilike(p["city"]),
               Festival.event_date.between(p["date_from"], p["date_to"]))
        .group_by(Festival.id, Festival.title, Festival.city, Festival.event_date,
                  Organizer.company_name)
        .having(performances >= p["min_count"])
        .order_by(total_fees.desc())
        .limit(20)
    )


def search_organizers_spending(p):
    """3. Організатори: назва (LIKE), період, хедлайнери чи ні - скільки витрачено на гонорари."""
    total_fees = func.sum(Lineup.fee_amount)
    return (
        select(Organizer.company_name.label("organizer"),
               func.count(distinct(Festival.id)).label("festivals"),
               func.count(Lineup.id).label("performances"),
               total_fees.label("total_fees"),
               func.round(func.avg(Lineup.fee_amount), 2).label("avg_fee"))
        .select_from(Organizer)
        .join(Organizer.festivals)
        .join(Festival.lineups)
        .where(Organizer.company_name.ilike(p["name"]),
               Festival.event_date.between(p["date_from"], p["date_to"]),
               Lineup.is_headliner == p["headliner"])
        .group_by(Organizer.id, Organizer.company_name)
        .order_by(total_fees.desc())
        .limit(20)
    )


SEARCHES = {
    "lineups_by_genre": search_lineups_by_genre,
    "festivals_by_city": search_festivals_by_city,
    "organizers_spending": search_organizers_spending,
}


class ModelError(Exception):
    """Помилка бази даних, перекладена зрозумілою мовою."""


class Model:
    def __init__(self):
        self.engine = get_engine()
        self.Session = get_session_factory(self.engine)
        # Перевіряємо з'єднання одразу. Якщо бази немає або пароль неправильний,
        # передаємо далі ту саму помилку psycopg, яку очікує main.py з РГР.
        try:
            with self.engine.connect():
                pass
        except OperationalError as e:
            raise e.orig

    def close(self):
        self.engine.dispose()

    # ---------- перегляд ----------
    def count(self, table):
        cls = MODELS[table]
        with self.Session() as session:
            return session.scalar(select(func.count()).select_from(cls))

    def get_all(self, table, limit):
        cls = MODELS[table]
        columns = [c.name for c in cls.__table__.columns]
        with self.Session() as session:
            objects = session.scalars(select(cls).order_by(cls.id).limit(limit)).all()
            rows = [tuple(getattr(obj, c) for c in columns) for obj in objects]
        return columns, rows

    def get_by_id(self, table, record_id):
        cls = MODELS[table]
        with self.Session() as session:
            obj = session.get(cls, record_id)
            if obj is None:
                return None
            return {c.name: getattr(obj, c.name) for c in cls.__table__.columns}

    # ---------- додавання, зміна, видалення ----------
    def add(self, table, values):
        """values - словник {стовпець: значення}. Повертає id нового запису."""
        with self.Session() as session:
            obj = MODELS[table](**values)
            try:
                session.add(obj)
                session.commit()
            except SQLAlchemyError as e:
                session.rollback()
                raise self._translate(e)
            return obj.id

    def update(self, table, record_id, values):
        """Змінює вказані стовпці запису. Повертає True, якщо запис знайдено."""
        with self.Session() as session:
            obj = session.get(MODELS[table], record_id)
            if obj is None:
                return False
            for column, value in values.items():
                setattr(obj, column, value)
            try:
                session.commit()
            except SQLAlchemyError as e:
                session.rollback()
                raise self._translate(e)
            return True

    def delete(self, table, record_id):
        """Повертає (чи видалено запис, скільки залежних записів база видалила каскадно)."""
        with self.Session() as session:
            obj = session.get(MODELS[table], record_id)
            if obj is None:
                return False, 0
            children = 0
            if table == "festivals":  # виступи фестивалю база видалить сама (ON DELETE CASCADE)
                children = session.scalar(
                    select(func.count()).select_from(Lineup).where(Lineup.festival_id == record_id))
            try:
                session.delete(obj)
                session.commit()
            except SQLAlchemyError as e:
                session.rollback()
                raise self._translate(e, deleting=True)
            return True, children

    # ---------- генерація (SQL-операція PostgreSQL) ----------
    def generate(self, table, n):
        """Генерує n випадкових записів. Повертає скільки рядків реально додано."""
        for parent in GENERATE_NEEDS.get(table, []):
            if self.count(parent) == 0:
                raise ModelError(f"Спочатку додайте записи в таблицю {parent}.")
        with self.Session() as session:
            try:
                result = session.execute(text(GENERATE_SQL[table]), {"n": n})
                session.commit()
            except SQLAlchemyError as e:
                session.rollback()
                raise self._translate(e)
            return result.rowcount

    # ---------- пошук ----------
    def search(self, name, params):
        """Виконує пошуковий запит name з параметрами params. Повертає (стовпці, рядки)."""
        with self.Session() as session:
            try:
                result = session.execute(SEARCHES[name](params))
            except SQLAlchemyError as e:
                raise self._translate(e)
            return list(result.keys()), [tuple(row) for row in result]

    # ---------- переклад помилок бази на зрозумілу мову ----------
    @staticmethod
    def _translate(e, deleting=False):
        # SQLAlchemy загортає помилку драйвера: справжня помилка psycopg лежить у e.orig
        orig = e.orig if isinstance(e, DBAPIError) else None
        name = getattr(getattr(orig, "diag", None), "constraint_name", None)
        if isinstance(orig, errors.ForeignKeyViolation):
            if deleting:
                return ModelError(DELETE_MESSAGES.get(name, "Не можна видалити: є пов'язані записи."))
            return ModelError(CONSTRAINT_MESSAGES.get(name, "Пов'язаного запису не існує."))
        if isinstance(orig, (errors.UniqueViolation, errors.CheckViolation)):
            return ModelError(CONSTRAINT_MESSAGES.get(name, "Дані порушують правила бази даних."))
        if isinstance(orig, errors.NotNullViolation):
            return ModelError("Обов'язкове поле не заповнено.")
        if isinstance(orig, errors.StringDataRightTruncation):
            return ModelError("Текст задовгий для цього поля.")
        if isinstance(orig, errors.NumericValueOutOfRange):
            return ModelError("Число завелике для цього поля.")
        return ModelError("Помилка бази даних. Перевірте введені дані.")
