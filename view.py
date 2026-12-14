"""View: усе, що користувач бачить у консолі, і введення з клавіатури."""

# Підписи стовпців для користувача
LABELS = {
    "company_name": "Назва компанії",
    "contact_email": "Електронна пошта",
    "title": "Назва фестивалю",
    "city": "Місто",
    "event_date": "Дата (РРРР-ММ-ДД)",
    "organizer_id": "id організатора",
    "name": "Ім'я / назва гурту",
    "genre": "Жанр",
    "country": "Країна",
    "festival_id": "id фестивалю",
    "artist_id": "id виконавця",
    "stage_name": "Сцена",
    "fee_amount": "Гонорар",
    "is_headliner": "Хедлайнер (так/ні)",
}


class View:
    def show_main_menu(self):
        print("\n========== МУЗИЧНИЙ ФЕСТИВАЛЬ ==========")
        print("1. Організатори")
        print("2. Фестивалі")
        print("3. Виконавці")
        print("4. Виступи")
        print("5. Генерація випадкових даних")
        print("6. Пошук")
        print("0. Вихід")
        return input("Оберіть пункт: ").strip()

    def show_table_menu(self, title):
        print(f"\n----- {title} -----")
        print("1. Показати записи")
        print("2. Додати запис")
        print("3. Редагувати запис")
        print("4. Видалити запис")
        print("0. Назад")
        return input("Оберіть пункт: ").strip()

    def show_table(self, columns, rows, total):
        if not rows:
            print("Таблиця порожня.")
            return
        # ширина кожної колонки = найдовше значення в ній (але не більше 30)
        text_rows = [[str(v) for v in row] for row in rows]
        widths = [len(c) for c in columns]
        for row in text_rows:
            for i, value in enumerate(row):
                widths[i] = min(max(widths[i], len(value)), 30)
        line = "-+-".join("-" * w for w in widths)
        print(" | ".join(c.ljust(w) for c, w in zip(columns, widths)))
        print(line)
        for row in text_rows:
            print(" | ".join(v[:w].ljust(w) for v, w in zip(row, widths)))
        if total == len(rows):
            print(f"Записів: {total}.")
        else:
            print(f"Показано {len(rows)} з {total} записів.")

    def show_generate_menu(self):
        print("\n----- Генерація випадкових даних -----")
        print("1. Організатори")
        print("2. Фестивалі")
        print("3. Виконавці")
        print("4. Виступи")
        print("0. Назад")
        return input("Для якої таблиці згенерувати дані: ").strip()

    def show_search_menu(self):
        print("\n----- Пошук -----")
        print("1. Виступи за жанром виконавця, гонораром і ознакою хедлайнера")
        print("2. Фестивалі за містом і датами з кількістю виступів")
        print("3. Витрати організаторів на гонорари за період")
        print("0. Назад")
        return input("Оберіть пункт: ").strip()

    def show_search_result(self, columns, rows, ms):
        if rows:
            self.show_table(columns, rows, len(rows))
        else:
            print("Нічого не знайдено.")
        print(f"Час виконання запиту: {ms:.2f} мс")

    def ask(self, text):
        return input(text).strip()

    def ask_field(self, column, current=None):
        """Питає значення поля. Під час редагування показує поточне значення."""
        label = LABELS.get(column, column)
        if current is None:
            return input(f"{label}: ").strip()
        return input(f"{label} [зараз: {current}] (Enter - не змінювати): ").strip()

    def confirm(self, text):
        return input(f"{text} (так/ні): ").strip().lower() in ("так", "т", "yes", "y")

    def show_message(self, text):
        print(text)

    def show_error(self, text):
        print(f"ПОМИЛКА: {text}")
