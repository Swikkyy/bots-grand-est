"""Ouvrier Bourse : cours gratuits via yfinance + indicateurs (variation, MM50, MM200, RSI14)."""
from __future__ import annotations

import math

import pandas as pd
import yfinance as yf

from common.base import make_item, run_worker

WORKER_NAME = "worker_bourse"
CATEGORY = "bourse"

TICKERS = [  # (symbole Yahoo, nom, type)
    ("^FCHI", "CAC 40", "indice"),
    ("^GSPC", "S&P 500", "indice"),
    ("CW8.PA", "Amundi MSCI World (PEA)", "etf"),
    ("MC.PA", "LVMH", "action"),
    ("TTE.PA", "TotalEnergies", "action"),
    ("AIR.PA", "Airbus", "action"),
]


def _num(x, nd=2):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(x) or math.isinf(x) else round(x, nd)


def rsi(close: pd.Series, period: int = 14):
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / period, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / period, adjust=False).mean()
    last_gain, last_loss = gain.iloc[-1], loss.iloc[-1]
    if last_loss == 0:
        return 100.0 if last_gain > 0 else 50.0
    return float(100 - 100 / (1 + last_gain / last_loss))


def pct(close: pd.Series, n: int):
    return (close.iloc[-1] / close.iloc[-1 - n] - 1) * 100 if len(close) > n else None


def indicators(close: pd.Series) -> dict:
    last = close.iloc[-1]
    year_start = close[close.index.year == close.index[-1].year]
    ytd = (last / year_start.iloc[0] - 1) * 100 if len(year_start) > 1 else None
    return {
        "last": _num(last), "var_1d": _num(pct(close, 1)), "var_5d": _num(pct(close, 5)),
        "var_1m": _num(pct(close, 21)), "var_ytd": _num(ytd),
        "ma50": _num(close.rolling(50).mean().iloc[-1]) if len(close) >= 50 else None,
        "ma200": _num(close.rolling(200).mean().iloc[-1]) if len(close) >= 200 else None,
        "rsi14": _num(rsi(close), 1) if len(close) > 15 else None,
        "as_of": close.index[-1].strftime("%Y-%m-%d"),
    }


def collect(ctx) -> list:
    items = []
    for symbol, name, kind in TICKERS:
        try:
            hist = yf.Ticker(symbol).history(period="2y", auto_adjust=True)
            close = hist["Close"].dropna()
            if len(close) < 20:
                raise ValueError("historique insuffisant")
            data = {"symbol": symbol, "name": name, "asset_type": kind, **indicators(close)}
        except Exception as exc:  # noqa: BLE001
            ctx.warn(f"{symbol}: {exc}")
            continue
        items.append(make_item(
            title=name, url=f"https://finance.yahoo.com/quote/{symbol}", source="Yahoo Finance (yfinance)",
            summary=f"{name}: {data['last']} ({data['var_1d']} %)", tags=["bourse", kind],
            published_at=data["as_of"], uid=f"bourse|{symbol}|{data['as_of']}",
            dedupe=False, data=data))
    return items


if __name__ == "__main__":
    run_worker(WORKER_NAME, CATEGORY, collect, "Cours et indicateurs techniques de base")
