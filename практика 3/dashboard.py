"""Материализация страницы с результатами и каталогом."""
import csv
from html import escape
import json
from pathlib import Path

root = Path(__file__).resolve().parent
out = root / "results"
catalog = json.loads((root / "catalog.json").read_text(encoding="utf-8"))
metrics = json.loads((out / "metrics.json").read_text(encoding="utf-8"))
with (out / "forecast.csv").open(encoding="utf-8") as file:
    rows = list(csv.DictReader(file))
last = rows[-1]
cards = []
for item in catalog:
    source = item["file"]
    if source:
        assert (root / source).is_file()
    parents = ", ".join(item["parents"]) or "исходный продукт"
    cards.append("<tr>" + "".join("<td>"+escape(str(v))+"</td>" for v in
        [item["id"], item["domain"], item["owner"], item["key"], item["unit"], item["contract"], parents])+"</tr>")
html = f"""<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Прогноз выручки</title><style>
body{{font:16px/1.5 system-ui;color:#183748;max-width:1120px;margin:32px auto;padding:0 20px}}
h1,h2{{line-height:1.15}} h1{{font-size:38px}} img{{width:100%}} table{{border-collapse:collapse;font-size:14px}}
td,th{{border-bottom:1px solid #ccd7db;padding:8px;text-align:left}} section{{overflow-x:auto}}
</style><main><h1>Прогноз выручки</h1><p>Учебное предприятие · синтетические данные</p>
<h2>{float(last['forecast']):.2f} тыс. руб. на {last['day']}</h2>
<p>MAE за 60 контрольных дней — {metrics['model']['MAE']:.2f} тыс. руб.
Базовый прогноз — {metrics['baseline']['MAE']:.2f} тыс. руб. по MAE.</p>
<img src="forecast.png" alt="Факт, однодневный прогноз и сезонный ориентир">
<p><a href="forecast.csv">Дневные значения CSV</a></p><h2>Каталог продуктов данных</h2>
<section><table><tr><th>Продукт</th><th>Домен</th><th>Владелец</th><th>Ключ</th><th>Единица</th><th>Контракт</th><th>Источники</th></tr>
{''.join(cards)}</table></section></main></html>"""
(out / "index.html").write_text(html, encoding="utf-8")
