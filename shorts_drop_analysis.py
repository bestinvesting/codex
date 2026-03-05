#!/usr/bin/env python3
"""유튜브 숏츠용 낙폭 이벤트 분석 (표 이미지 SVG + CSV 저장)."""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import math
import random
import statistics
import urllib.parse
import urllib.request
from pathlib import Path


def download_prices_yahoo_chart(ticker: str, start: str, end: str | None) -> list[tuple[dt.date, float]]:
    start_dt = dt.datetime.strptime(start, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc)
    end_dt = (
        dt.datetime.strptime(end, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc)
        if end
        else dt.datetime.now(dt.timezone.utc)
    )
    period1 = int(start_dt.timestamp())
    period2 = int(end_dt.timestamp())

    symbol = urllib.parse.quote(ticker, safe="")
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
        f"?period1={period1}&period2={period2}&interval=1d&events=history"
    )

    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.loads(resp.read().decode("utf-8"))

    result = payload["chart"]["result"][0]
    timestamps = result.get("timestamp", [])
    closes = result["indicators"]["quote"][0]["close"]

    series: list[tuple[dt.date, float]] = []
    for ts, close in zip(timestamps, closes):
        if close is None:
            continue
        day = dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc).date()
        series.append((day, float(close)))

    if not series:
        raise ValueError(f"가격 데이터를 불러오지 못했습니다: {ticker}")
    return series


def load_prices_csv(path: Path) -> list[tuple[dt.date, float]]:
    series: list[tuple[dt.date, float]] = []
    with path.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            d = dt.datetime.strptime(row["Date"], "%Y-%m-%d").date()
            c = float(row["Close"])
            series.append((d, c))
    if not series:
        raise ValueError(f"CSV 데이터가 비어 있습니다: {path}")
    return series


def save_sample_csv(path: Path, days: int = 800) -> None:
    random.seed(42)
    start = dt.date(2020, 1, 1)
    price = 100.0
    rows = []
    for i in range(days):
        day = start + dt.timedelta(days=i)
        if day.weekday() >= 5:
            continue
        drift = 0.0002
        shock = random.gauss(0, 0.013)
        price *= 1 + drift + shock
        rows.append({"Date": day.isoformat(), "Close": round(price, 4)})
    write_csv(path, rows)


def pct_change(values: list[float], span: int) -> list[float | None]:
    out: list[float | None] = [None] * len(values)
    for i in range(span, len(values)):
        prev = values[i - span]
        if prev == 0:
            continue
        out[i] = values[i] / prev - 1.0
    return out


def build_event_rows(series: list[tuple[dt.date, float]], span: int, top_n: int = 10) -> list[dict[str, float | str]]:
    dates = [d for d, _ in series]
    close = [c for _, c in series]
    drop = pct_change(close, span)

    candidates = [(i, r) for i, r in enumerate(drop) if r is not None]
    candidates.sort(key=lambda x: x[1])
    selected = candidates[:top_n]

    rows: list[dict[str, float | str]] = []
    for idx, d in selected:
        base = close[idx]
        row: dict[str, float | str] = {
            "Date": dates[idx].isoformat(),
            f"{span}D Drop": d,
        }
        for h in (1, 5, 10):
            if idx + h < len(close):
                row[f"+{h}D Return"] = close[idx + h] / base - 1.0
            else:
                row[f"+{h}D Return"] = math.nan
        rows.append(row)
    return rows


def build_summary(rows: list[dict[str, float | str]]) -> list[dict[str, float | int]]:
    summary: list[dict[str, float | int]] = []
    for key in ("+1D Return", "+5D Return", "+10D Return"):
        vals = [float(r[key]) for r in rows if not math.isnan(float(r[key]))]
        n = len(vals)
        mean = statistics.fmean(vals) if n else math.nan
        std = statistics.stdev(vals) if n > 1 else math.nan
        t_stat = mean / (std / math.sqrt(n)) if n > 1 and std > 0 else math.nan
        summary.append({"Horizon": key, "N": n, "Mean": mean, "Std": std, "t-stat": t_stat})
    return summary


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def p(v: float | int | str, kind: str = "pct") -> str:
    if isinstance(v, str):
        return v
    if isinstance(v, int):
        return str(v)
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "-"
    if kind == "pct":
        return f"{v * 100:.2f}%"
    if kind == "num":
        return f"{v:.2f}"
    return str(v)


def save_svg_table(detail: list[dict], summary: list[dict], title: str, out_path: Path) -> None:
    headers1 = list(detail[0].keys())
    headers2 = list(summary[0].keys())

    col_w = 220
    row_h = 46
    m = 30
    w = max(len(headers1), len(headers2)) * col_w + m * 2
    h = m * 5 + row_h * (len(detail) + len(summary) + 5)

    def rect(x: int, y: int, width: int, height: int, fill: str) -> str:
        return f'<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="{fill}" stroke="#444"/>'

    def text(x: int, y: int, s: str, size: int = 16, bold: bool = False) -> str:
        weight = "700" if bold else "400"
        esc = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        return f'<text x="{x}" y="{y}" font-size="{size}" font-family="Arial, sans-serif" font-weight="{weight}">{esc}</text>'

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}">',
        '<rect width="100%" height="100%" fill="white"/>',
        text(m, m + 5, title, 26, True),
    ]

    y = m + 28
    for j, hd in enumerate(headers1):
        x = m + j * col_w
        parts.append(rect(x, y, col_w, row_h, "#DDEBFF"))
        parts.append(text(x + 8, y + 30, hd, 15, True))
    y += row_h

    for i, row in enumerate(detail):
        for j, hd in enumerate(headers1):
            x = m + j * col_w
            fill = "#FFFFFF" if i % 2 == 0 else "#F7F7F7"
            parts.append(rect(x, y, col_w, row_h, fill))
            kind = "pct" if "Drop" in hd or "Return" in hd else "txt"
            parts.append(text(x + 8, y + 30, p(row[hd], kind), 14, False))
        y += row_h

    y += 20
    parts.append(text(m, y, "Statistical Summary", 20, True))
    y += 12
    for j, hd in enumerate(headers2):
        x = m + j * col_w
        parts.append(rect(x, y, col_w, row_h, "#FFEFD8"))
        parts.append(text(x + 8, y + 30, hd, 15, True))
    y += row_h

    for i, row in enumerate(summary):
        for j, hd in enumerate(headers2):
            x = m + j * col_w
            fill = "#FFFFFF" if i % 2 == 0 else "#F7F7F7"
            parts.append(rect(x, y, col_w, row_h, fill))
            kind = "num" if hd == "t-stat" else ("pct" if hd in ("Mean", "Std") else "txt")
            parts.append(text(x + 8, y + 30, p(row[hd], kind), 14, False))
        y += row_h

    parts.append("</svg>")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(parts), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="낙폭 이벤트 분석 이미지 생성")
    parser.add_argument("--ticker", default="^KS11", help="Yahoo Finance 티커")
    parser.add_argument("--start", default="2000-01-01", help="시작일 YYYY-MM-DD")
    parser.add_argument("--end", default=None, help="종료일 YYYY-MM-DD")
    parser.add_argument("--outdir", default="outputs", help="저장 경로")
    parser.add_argument("--input-csv", default=None, help="Date,Close 형식의 로컬 CSV 경로")
    parser.add_argument("--make-sample-csv", default=None, help="샘플 CSV를 생성할 파일 경로")
    args = parser.parse_args()

    if args.make_sample_csv:
        save_sample_csv(Path(args.make_sample_csv))
        print(f"샘플 CSV 생성 완료: {args.make_sample_csv}")
        return

    if args.input_csv:
        series = load_prices_csv(Path(args.input_csv))
    else:
        series = download_prices_yahoo_chart(args.ticker, args.start, args.end)

    table1 = build_event_rows(series, span=1, top_n=10)
    stat1 = build_summary(table1)
    table2 = build_event_rows(series, span=2, top_n=10)
    stat2 = build_summary(table2)

    outdir = Path(args.outdir)
    write_csv(outdir / "table1_1day_drop_top10.csv", table1)
    write_csv(outdir / "table1_1day_drop_summary.csv", stat1)
    write_csv(outdir / "table2_2day_drop_top10.csv", table2)
    write_csv(outdir / "table2_2day_drop_summary.csv", stat2)

    save_svg_table(table1, stat1, f"Table1: 1일 최대 낙폭 이벤트 Top10 ({args.ticker})", outdir / "table1_1day_drop_top10.svg")
    save_svg_table(table2, stat2, f"Table2: 2일 최대 낙폭 이벤트 Top10 ({args.ticker})", outdir / "table2_2day_drop_top10.svg")

    print("완료: CSV/SVG 파일 생성")


if __name__ == "__main__":
    main()
