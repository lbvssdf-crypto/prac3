"""Дневной прогноз выручки. Запуск из любого каталога: python prototype.py."""
import csv
from datetime import date, timedelta
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent
DATA, OUT = ROOT / "data", ROOT / "results"
START = date(2025, 1, 1)
N = 365
FIRST_TEST = 305


def day(i):
    return (START + timedelta(days=i)).isoformat()


def write_csv(path, header, rows):
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(header)
        writer.writerows(rows)


def generate():
    rng = np.random.default_rng(42)
    history = []
    rate = previous = 90.0
    with (DATA / "rates.jsonl").open("w", encoding="utf-8") as stream:
        for i in range(-1, N):
            for hour in (10, 16):
                rate = round(90 + 0.96 * (rate - 90) + rng.normal(0, 0.8), 3)
                event = dict(id=f"{day(i)}-{hour}", ts=f"{day(i)}T{hour}:00:00+03:00", rate=rate)
                line = json.dumps(event) + "\n"
                stream.write(line)
                if i % 30 == 0 and hour == 16:
                    stream.write(line)
            if i >= 0:
                weekday = (START + timedelta(days=i)).weekday()
                sales = 650 + 0.45*i + 7*(previous-90) + [5, 0, 10, 20, 45, 80, 55][weekday]
                history.append((day(i), round(sales + rng.normal(0, 10), 2)))
            previous = rate
    write_csv(DATA / "sales.csv", ["day", "revenue_k_rub"], history)


def consume(db, limit=None):
    """Фиксируем событие и позицию следующей строки одной транзакцией."""
    offset = db.execute("SELECT pos FROM checkpoint").fetchone()[0]
    with (DATA / "rates.jsonl").open("rb") as stream:
        stream.seek(offset)
        for index, line in enumerate(iter(stream.readline, b""), 1):
            event = json.loads(line)
            with db:
                db.execute("INSERT OR IGNORE INTO rates VALUES(?,?,?)",
                           (event["id"], event["ts"], event["rate"]))
                db.execute("UPDATE checkpoint SET pos=?", (stream.tell(),))
            if index == limit:
                break


def features(i, rate):
    weekday = (START + timedelta(days=i)).weekday()
    return [1, i, rate-90] + [int(weekday == k) for k in range(1, 7)]


def run():
    OUT.mkdir(exist_ok=True)
    DATA.mkdir(exist_ok=True)
    generate()
    with TemporaryDirectory() as work:
        database = Path(work) / "demo.sqlite"
        db = sqlite3.connect(database)
        db.executescript("""
        CREATE TABLE sales(day TEXT PRIMARY KEY, revenue REAL CHECK(revenue>=0));
        CREATE TABLE rates(id TEXT PRIMARY KEY, ts TEXT NOT NULL, rate REAL CHECK(rate>0));
        CREATE TABLE checkpoint(pos INTEGER);
        INSERT INTO checkpoint VALUES(0);
        """)
        with (DATA / "sales.csv").open(encoding="utf-8") as file:
            db.executemany("INSERT INTO sales VALUES(?,?)",
                           ((r["day"], float(r["revenue_k_rub"])) for r in csv.DictReader(file)))
        consume(db, 100)
        db.close()
        db = sqlite3.connect(database)
        consume(db)
        count = db.execute("SELECT count(*) FROM rates").fetchone()[0]
        with db:
            db.execute("UPDATE checkpoint SET pos=0")
        consume(db)
        assert count == db.execute("SELECT count(*) FROM rates").fetchone()[0] == 2*(N+1)
        rates = dict(db.execute("""SELECT substr(ts,1,10), rate FROM (
             SELECT ts, rate, row_number() OVER (PARTITION BY substr(ts,1,10) ORDER BY ts DESC) AS rn
             FROM rates) WHERE rn=1"""))
        rows = db.execute("SELECT day,revenue FROM sales ORDER BY day").fetchall()
        db.close()
    assert [r[0] for r in rows] == [day(i) for i in range(N)]
    y = np.array([r[1] for r in rows])
    x = np.array([features(i, rates[day(i-1)]) for i in range(N+1)])
    forecasts = []
    for i in range(FIRST_TEST, N+1):
        coefficients = np.linalg.lstsq(x[:i], y[:i], rcond=None)[0]
        forecasts.append(float(x[i] @ coefficients))
    actual = y[FIRST_TEST:]
    pred = np.array(forecasts[:-1])
    baseline = y[FIRST_TEST-7:N-7]
    records = [(day(i), y[i], round(forecasts[i-FIRST_TEST], 6), y[i-7])
               for i in range(FIRST_TEST, N)]
    records.append((day(N), "", round(forecasts[-1], 6), y[-7]))
    write_csv(OUT / "forecast.csv", ["day", "actual", "forecast", "seasonal_naive"], records)
    metrics = {}
    for name, estimate in [("model", pred), ("baseline", baseline)]:
        err = estimate-actual
        metrics[name] = dict(MAE=float(np.abs(err).mean()), RMSE=float(np.sqrt((err**2).mean())),
                             WAPE=float(100*np.abs(err).sum()/actual.sum()))
    (OUT / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    fig, ax = plt.subplots(figsize=(11, 4.8), layout="constrained")
    dates = [START + timedelta(days=i) for i in range(FIRST_TEST, N+1)]
    ax.plot(dates[:-1], baseline, color="#aaa", linestyle=":", label="Факт неделю назад")
    ax.plot(dates[:-1], actual, color="#153656", label="Факт", linewidth=2)
    ax.plot(dates, forecasts, color="#d06927", linestyle="--", label="Прогноз на сутки")
    ax.scatter(dates[-1], forecasts[-1], color="#d06927", zorder=3)
    ax.set(title="Дневная выручка предприятия", ylabel="тыс. руб.", xlabel="Дата прогноза")
    ax.grid(axis="y", alpha=.2)
    ax.legend(ncol=3, loc="upper left")
    fig.savefig(OUT / "forecast.png", dpi=150)
    plt.close(fig)
    print(json.dumps(metrics, indent=2), records[-1], count)


if __name__ == "__main__":
    run()
