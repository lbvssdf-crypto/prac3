"""Расчетные допущения проекта. Денежная единица — рубль."""
import csv
from pathlib import Path

OUT = Path(__file__).resolve().parent / "results"
OUT.mkdir(exist_ok=True)
items = [
    ("ВМ обработки, API и каталога", 3, 13500),
    ("Узлы Kafka", 3, 8200),
    ("PostgreSQL с репликой, узел", 2, 12500),
    ("Объектное хранилище, ГБ·мес", 2000, 3),
    ("Резервная копия, ГБ·мес", 1000, 2),
    ("Сеть, журналы и балансировщик, пакет", 1, 12500),
    ("Эксплуатация, чел.·ч", 24, 1800),
]
with (OUT / "tco.csv").open("w", newline="", encoding="utf-8") as file:
    writer = csv.writer(file)
    writer.writerow(["Статья", "Количество", "Ставка", "В месяц", "За 36 месяцев"])
    for name, qty, price in items:
        writer.writerow([name, qty, price, qty*price, 36*qty*price])
monthly = sum(q*p for _, q, p in items)
setup = 100*1800
a = .99
quorum = a**3 + 3*a*a*(1-a)
pair = 1-(1-a)**2
# Последовательные группы независимы условно при отсутствии общего сбоя.
fresh = .9995 * .9999 * pair * quorum * pair * .9999
read = .9995 * .9999 * pair * pair
print(monthly, setup, setup+36*monthly, setup+36*(monthly+1200))
for name, value in [("Kafka", quorum), ("read", read), ("fresh", fresh)]:
    print(name, value, (1-value)*365*24)
