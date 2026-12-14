"""Перевірка: ORM-версія Model (ЛР2) повертає те саме, що SQL-версія з РГР.
Запуск:  python compare_with_rgr.py
SQL-версія Model з РГР лежить у папці rgr_version (скопійована без змін)."""
import importlib.util
import os
import sys
from datetime import date
from decimal import Decimal

HERE = os.path.dirname(os.path.abspath(__file__))
RGR = os.path.join(HERE, "rgr_version")


def load_model(folder):
    """Завантажує model.py і його db.py з указаної папки як окремий модуль."""
    for name in ("db", "model", "orm_models"):
        sys.modules.pop(name, None)
    sys.path.insert(0, folder)
    spec = importlib.util.spec_from_file_location("model", os.path.join(folder, "model.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    sys.path.pop(0)
    return module


os.chdir(HERE)                      # обидві версії беруть параметри з одного файлу .env
sql_model = load_model(RGR).Model()
orm_model = load_model(HERE).Model()

checks = []
for table in ("organizers", "festivals", "artists", "lineups"):
    checks.append((f"count({table})", sql_model.count(table), orm_model.count(table)))
    checks.append((f"get_all({table}, 50)", sql_model.get_all(table, 50), orm_model.get_all(table, 50)))
    checks.append((f"get_by_id({table}, 1)", sql_model.get_by_id(table, 1), orm_model.get_by_id(table, 1)))

searches = {
    "lineups_by_genre": {"genre": "%rock%", "fee_min": Decimal(100000),
                         "fee_max": Decimal(300000), "headliner": True},
    "festivals_by_city": {"city": "%ки%", "date_from": date(2022, 1, 1),
                          "date_to": date(2024, 12, 31), "min_count": 50},
    "organizers_spending": {"name": "%sound%", "date_from": date(2021, 1, 1),
                            "date_to": date(2025, 12, 31), "headliner": False},
}
for name, params in searches.items():
    checks.append((f"search({name})", sql_model.search(name, params), orm_model.search(name, params)))

print(f"{'Метод Model':40} Результат")
print("-" * 60)
for title, old, new in checks:
    print(f"{title:40} {'збігається' if old == new else 'ВІДРІЗНЯЄТЬСЯ'}")
same = sum(old == new for _, old, new in checks)
print("-" * 60)
print(f"Збіглося {same} з {len(checks)} перевірок")
sql_model.close()
orm_model.close()
