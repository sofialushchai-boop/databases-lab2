"""Точка входу: створює Model, View і Controller та запускає програму."""
import psycopg

from controller import Controller
from model import Model
from view import View


def main():
    try:
        model = Model()
    except psycopg.OperationalError:
        print("Не вдалося підключитися до бази даних. Перевірте налаштування у файлі .env.")
        return
    controller = Controller(model, View())
    try:
        controller.run()
    finally:
        model.close()


if __name__ == "__main__":
    main()
