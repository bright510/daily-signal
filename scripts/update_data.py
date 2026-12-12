#!/usr/bin/env python3
"""매일 자산 시그널 — 시세 수집 스크립트

Yahoo Finance(DBC·TIP 일별 종가)와 업비트(KRW-BTC)에서 시세를 받아 data.json을 갱신합니다.
GitHub Actions(.github/workflows/update-data.yml)에서 매일 한국시간 07:35경 실행됩니다.

- 조회에 실패한 자산은 기존 data.json 값을 그대로 둡니다(사이트가 빈 값으로 덮이지 않도록).
- 모든 시각은 Asia/Seoul 기준으로 표기합니다.
"""

import calendar
import datetime
import json
import os
import sys
import time
import urllib.error
import urllib.request

DATA_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data.json")
KST = datetime.timezone(datetime.timedelta(hours=9))
UA = "Mozilla/5.0 (compatible; daily-signal-bot/1.0; +https://github.com/bright510/daily-signal)"

DEFAULTS = {
    "dbc": {
        "price": 28.73,
        "prev_1y_price": 23.11,
        "prev_1y_date": "2025-12-11",
        "yoy_pct": 24.32,
        "as_of": "2026-12-11",
        "triggered": False,
    },
    "tip": {
        "price": 104.90,
        "as_of": "2026-12-11",
        "periods": [
            {"label": "1개월", "date": "2026-11-11", "price": 105.26, "pct": -0.34},
            {"label": "3개월", "date": "2026-09-11", "price": 105.84, "pct": -0.89},
            {"label": "6개월", "date": "2026-06-11", "price": 109.60, "pct": -4.29},
            {"label": "12개월", "date": "2025-12-11", "price": 110.40, "pct": -4.98},
        ],
        "all_136_positive": False,
    },
    "btc": {
        "price": 63188000,
        "change_pct": -0.73,
        "target": 73000000,
        "as_of": "2026-12-12",
        "reached": False,
    },
}

BTC_TARGET = 73000000


def fetch_json(url: str, timeout: int = 20, attempts: int = 3):
    last_err = None
    for i in range(attempts):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001 - 로그 후 재시도
            last_err = exc
            print(f"  ! fetch failed ({i + 1}/{attempts}): {url} -> {exc}", file=sys.stderr)
            time.sleep(2 * (i + 1))
    raise last_err  # type: ignore[misc]


def subtract_months(d: datetime.date, months: int) -> datetime.date:
    y = d.year + (d.month - 1 - months) // 12
    m = (d.month - 1 - months) % 12 + 1
    day = min(d.day, calendar.monthrange(y, m)[1])
    return datetime.date(y, m, day)


def yahoo_series(symbol: str):
    """일별 종가 시계열 [(date, close)] — 최근 2년."""
    urls = [
        f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=2y&interval=1d",
        f"https://query2.finance.yahoo.com/v8/finance/chart/{symbol}?range=2y&interval=1d",
    ]
    last_err = None
    raw = None
    for url in urls:
        try:
            raw = fetch_json(url)
            break
        except Exception as exc:  # noqa: BLE001
            last_err = exc
    if raw is None:
        raise last_err  # type: ignore[misc]

    result = raw["chart"]["result"][0]
    timestamps = result["timestamp"]
    closes = result["indicators"]["quote"][0]["close"]
    points = []
    for t, c in zip(timestamps, closes):
        if c is None:
            continue
        d = datetime.datetime.fromtimestamp(t, datetime.timezone.utc).date()
        points.append((d, float(c)))
    if not points:
        raise ValueError(f"no price points for {symbol}")
    return points


def build_dbc() -> dict:
    points = yahoo_series("DBC")
    latest_d, latest_c = points[-1]
    target = subtract_months(latest_d, 12)
    past = [p for p in points if p[0] <= target]
    if not past:
        raise ValueError("DBC: no point a year back")
    base_d, base_c = past[-1]
    yoy = round((latest_c / base_c - 1.0) * 100.0, 2)
    return {
        "price": round(latest_c, 2),
        "prev_1y_price": round(base_c, 2),
        "prev_1y_date": base_d.isoformat(),
        "yoy_pct": yoy,
        "as_of": latest_d.isoformat(),
        "triggered": yoy <= 15.0,
    }


def build_tip() -> dict:
    points = yahoo_series("TIP")
    latest_d, latest_c = points[-1]
    periods = []
    for months, label in [(1, "1개월"), (3, "3개월"), (6, "6개월"), (12, "12개월")]:
        target = subtract_months(latest_d, months)
        past = [p for p in points if p[0] <= target]
        if not past:
            raise ValueError(f"TIP: no point {months} month(s) back")
        base_d, base_c = past[-1]
        periods.append({
            "label": label,
            "date": base_d.isoformat(),
            "price": round(base_c, 2),
            "pct": round((latest_c / base_c - 1.0) * 100.0, 2),
        })
    return {
        "price": round(latest_c, 2),
        "as_of": latest_d.isoformat(),
        "periods": periods,
        "all_136_positive": all(p["pct"] > 0 for p in periods[:3]),
    }


def build_btc() -> dict:
    arr = fetch_json("https://api.upbit.com/v1/ticker?markets=KRW-BTC")
    item = arr[0]
    price = int(item["trade_price"])
    change = round(float(item["signed_change_rate"]) * 100.0, 2)
    ts_ms = int(item.get("trade_timestamp") or item.get("timestamp") or 0)
    if ts_ms:
        as_of = datetime.datetime.fromtimestamp(ts_ms / 1000.0, KST).strftime("%m-%d %H:%M 실시간")
    else:
        as_of = datetime.datetime.now(KST).strftime("%m-%d %H:%M")
    return {
        "price": price,
        "change_pct": change,
        "target": BTC_TARGET,
        "as_of": as_of,
        "reached": price >= BTC_TARGET,
    }


def load_existing() -> dict:
    try:
        with open(DATA_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data
    except Exception as exc:  # noqa: BLE001
        print(f"existing data.json not readable: {exc}", file=sys.stderr)
    return {}


def main() -> int:
    existing = load_existing()
    data = {
        "dbc": existing.get("dbc") or DEFAULTS["dbc"],
        "tip": existing.get("tip") or DEFAULTS["tip"],
        "btc": existing.get("btc") or DEFAULTS["btc"],
    }
    failures = []

    for key, builder in (("dbc", build_dbc), ("tip", build_tip), ("btc", build_btc)):
        try:
            data[key] = builder()
            print(f"OK  {key}: {json.dumps(data[key], ensure_ascii=False)}")
        except Exception as exc:  # noqa: BLE001 - 한 자산 실패가 전체를 막지 않게
            failures.append(key)
            print(f"FAIL {key}: {exc} (keeping previous values)", file=sys.stderr)

    data["updated_at"] = datetime.datetime.now(KST).replace(microsecond=0).isoformat()
    data["updated_by"] = "GitHub Actions (update-data.yml)"

    with open(DATA_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print(f"wrote {DATA_PATH}")
    if len(failures) == 3:
        print("all sources failed", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
