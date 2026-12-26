from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from typing import Protocol


@dataclass(frozen=True)
class DailyBar:
    symbol: str
    date: date
    source: str
    open: float
    high: float
    low: float
    close: float
    # 由适配器确认交易日、收盘状态和可比口径。
    closed: bool
    basis: str = ""
    volume: float | None = None


class DailySource(Protocol):
    name: str

    def fetch_daily(self, symbol: str, start_date: date, end_date: date) -> Iterable[DailyBar]:
        ...
