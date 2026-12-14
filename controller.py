"""Controller: приймає вибір користувача, звертається до Model і передає результат у View."""
import time
from datetime import date
from decimal import Decimal, InvalidOperation

from model import TABLES, ModelError

# пункт меню -> (назва таблиці в базі, назва для користувача)
MENU_TABLES = {
    "1": ("organizers", "Організатори"),
    "2": ("festivals", "Фестивалі"),
    "3": ("artists", "Виконавці"),
    "4": ("lineups", "Виступи"),
}
SHOW_LIMIT = 50  # скільки рядків показувати за раз


def convert(text, kind):
    """Перетворює введений текст у потрібний тип. Якщо формат неправильний - ValueError."""
    if text == "":
        raise ValueError("значення не може бути порожнім")
    if kind == "int":
        if not text.isdigit():
            raise ValueError("потрібне ціле число")
        return int(text)
    if kind == "date":
        try:
            return date.fromisoformat(text)
        except ValueError:
            raise ValueError("дата має бути у форматі РРРР-ММ-ДД, наприклад 2026-07-11")
    if kind == "money":
        try:
            return Decimal(text.replace(",", "."))
        except InvalidOperation:
            raise ValueError("потрібне число, наприклад 15000 або 15000.50")
    if kind == "bool":
        if text.lower() in ("так", "т", "true", "1"):
            return True
        if text.lower() in ("ні", "н", "false", "0"):
            return False
        raise ValueError("введіть так або ні")
    return text


class Controller:
    def __init__(self, model, view):
        self.model = model
        self.view = view

    def run(self):
        while True:
            choice = self.view.show_main_menu()
            if choice == "0":
                self.view.show_message("До побачення!")
                break
            if choice in MENU_TABLES:
                table, title = MENU_TABLES[choice]
                self.table_menu(table, title)
            elif choice == "5":
                self.generate_menu()
            elif choice == "6":
                self.search_menu()
            else:
                self.view.show_message("Немає такого пункту меню.")

    def table_menu(self, table, title):
        actions = {"1": self.show_records, "2": self.add_record,
                   "3": self.edit_record, "4": self.delete_record}
        while True:
            choice = self.view.show_table_menu(title)
            if choice == "0":
                break
            if choice in actions:
                try:
                    actions[choice](table)
                except ModelError as e:
                    self.view.show_error(str(e))
            else:
                self.view.show_message("Немає такого пункту меню.")

    def generate_menu(self):
        while True:
            choice = self.view.show_generate_menu()
            if choice == "0":
                break
            if choice not in MENU_TABLES:
                self.view.show_message("Немає такого пункту меню.")
                continue
            table, title = MENU_TABLES[choice]
            text = self.view.ask("Скільки записів згенерувати: ")
            if not text.isdigit() or int(text) == 0:
                self.view.show_error("Потрібне ціле число більше нуля.")
                continue
            n = int(text)
            try:
                start = time.perf_counter()
                added = self.model.generate(table, n)
                ms = (time.perf_counter() - start) * 1000
            except ModelError as e:
                self.view.show_error(str(e))
                continue
            self.view.show_message(f"{title}: додано {added} записів за {ms:.0f} мс.")
            if added < n:
                self.view.show_message(f"{n - added} випадкових пар (фестиваль, виконавець) вже існували "
                                       f"і були пропущені через правило UNIQUE.")

    # Для кожного пошуку: які значення питати у користувача (ключ, підпис, тип)
    SEARCHES = {
        "1": ("lineups_by_genre", [
            ("genre", "Жанр або його частина (наприклад, rock)", "like"),
            ("fee_min", "Гонорар від", "money"),
            ("fee_max", "Гонорар до", "money"),
            ("headliner", "Хедлайнер (так/ні)", "bool")]),
        "2": ("festivals_by_city", [
            ("city", "Місто або його частина (наприклад, Київ)", "like"),
            ("date_from", "Дата від (РРРР-ММ-ДД)", "date"),
            ("date_to", "Дата до (РРРР-ММ-ДД)", "date"),
            ("min_count", "Мінімальна кількість виступів", "int")]),
        "3": ("organizers_spending", [
            ("name", "Назва організатора або її частина (наприклад, Sound)", "like"),
            ("date_from", "Дата від (РРРР-ММ-ДД)", "date"),
            ("date_to", "Дата до (РРРР-ММ-ДД)", "date"),
            ("headliner", "Рахувати виступи хедлайнерів - так, звичайні - ні", "bool")]),
    }

    def search_menu(self):
        while True:
            choice = self.view.show_search_menu()
            if choice == "0":
                break
            if choice not in self.SEARCHES:
                self.view.show_message("Немає такого пункту меню.")
                continue
            name, fields = self.SEARCHES[choice]
            params = {}
            for key, label, kind in fields:
                while True:
                    text = self.view.ask(f"{label}: ")
                    try:
                        if kind == "like":
                            if text == "":
                                raise ValueError("значення не може бути порожнім")
                            params[key] = f"%{text}%"  # шаблон для LIKE: «містить текст»
                        else:
                            params[key] = convert(text, kind)
                        break
                    except ValueError as e:
                        self.view.show_error(f"{e}. Спробуйте ще раз.")
            try:
                start = time.perf_counter()
                columns, rows = self.model.search(name, params)
                ms = (time.perf_counter() - start) * 1000
            except ModelError as e:
                self.view.show_error(str(e))
                continue
            self.view.show_search_result(columns, rows, ms)

    def show_records(self, table):
        columns, rows = self.model.get_all(table, SHOW_LIMIT)
        total = self.model.count(table)
        self.view.show_table(columns, rows, total)

    def ask_id(self):
        text = self.view.ask("Введіть id запису: ")
        if not text.isdigit():
            self.view.show_error("id має бути цілим числом.")
            return None
        return int(text)

    def add_record(self, table):
        values = {}
        for column, kind in TABLES[table]:
            while True:
                try:
                    values[column] = convert(self.view.ask_field(column), kind)
                    break
                except ValueError as e:
                    self.view.show_error(f"{e}. Спробуйте ще раз.")
        new_id = self.model.add(table, values)
        self.view.show_message(f"Запис додано, id = {new_id}.")

    def edit_record(self, table):
        record_id = self.ask_id()
        if record_id is None:
            return
        record = self.model.get_by_id(table, record_id)
        if record is None:
            self.view.show_error("Запис з таким id не знайдено.")
            return
        values = {}
        for column, kind in TABLES[table]:
            while True:
                text = self.view.ask_field(column, record[column])
                if text == "":  # Enter - залишаємо як було
                    break
                try:
                    values[column] = convert(text, kind)
                    break
                except ValueError as e:
                    self.view.show_error(f"{e}. Спробуйте ще раз.")
        if not values:
            self.view.show_message("Нічого не змінено.")
            return
        self.model.update(table, record_id, values)
        self.view.show_message("Запис оновлено.")

    def delete_record(self, table):
        record_id = self.ask_id()
        if record_id is None:
            return
        if not self.view.confirm(f"Точно видалити запис з id = {record_id}?"):
            self.view.show_message("Видалення скасовано.")
            return
        deleted, children = self.model.delete(table, record_id)
        if not deleted:
            self.view.show_error("Запис з таким id не знайдено.")
        elif children:
            self.view.show_message(f"Запис видалено. Разом з ним база автоматично видалила "
                                   f"пов'язані виступи ({children} шт.), бо діє ON DELETE CASCADE.")
        else:
            self.view.show_message("Запис видалено.")
