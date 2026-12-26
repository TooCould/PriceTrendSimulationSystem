import math
import struct
from datetime import date, datetime, timezone

from .models import DailyBar

PRICES = ("open", "high", "low", "close")


def normalize(bar: DailyBar, symbol: str) -> dict:
    if bar.symbol != symbol:
        raise ValueError("品种不匹配")
    if type(bar.date) is not date or bar.date > datetime.now(timezone.utc).date():
        raise ValueError("日期无效或尚未到达")
    if bar.closed is not True:
        raise ValueError("尚未确认收盘")
    if not isinstance(bar.basis, str):
        raise ValueError("非法报价口径")
    row = {"basis": bar.basis.strip(), "volume": None}
    for key in (*PRICES, "volume"):
        value = getattr(bar, key)
        if key == "volume" and value is None:
            continue
        if isinstance(value, bool):
            raise ValueError(f"{key} 不能是布尔值")
        number = float(value)
        if not math.isfinite(number) or number < 0 or (key != "volume" and number == 0):
            raise ValueError(f"{key} 超出有效范围")
        row[key] = number
    if not all(row["low"] <= row[key] <= row["high"] for key in ("open", "close")):
        raise ValueError("高低价与开收盘价不一致")
    return row


def verify(primary: dict, reference: dict | None) -> tuple[str, list[str]]:
    if not reference or not primary["basis"] or primary["basis"] != reference["basis"]:
        return "UNVERIFIED", []

    def bits(value):
        return int.from_bytes(struct.pack(">d", value), "big")

    differences = [key for key in PRICES if bits(primary[key]) ^ bits(reference[key])]
    return ("CONFLICT" if differences else "PASSED"), differences
