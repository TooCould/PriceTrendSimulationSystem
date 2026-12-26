import csv
import json
from datetime import date
from pathlib import Path

from .models import DailyBar
from .service import MarketService


def register(commands):
    parser = commands.add_parser("market", help="管理本地历史行情")
    actions = parser.add_subparsers(dest="action", required=True)
    for name in ("status", "list", "anomalies", "import", "export"):
        action = actions.add_parser(name)
        action.add_argument("--asset", default="XAUUSD")
        action.add_argument("--json", action="store_true")
        if name in ("import", "export"):
            action.add_argument("file", type=Path)
        if name in ("list", "export"):
            action.add_argument("--start", type=date.fromisoformat)
            action.add_argument("--end", type=date.fromisoformat)
            action.add_argument("--limit", type=int)


FIELDS = ("symbol", "date", "source", "open", "high", "low", "close", "volume", "closed", "basis")


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream, strict=True)
        if not rows.fieldnames or sorted(rows.fieldnames) != sorted(FIELDS):
            raise ValueError("CSV 表头应包含 " + ",".join(FIELDS))
        for row in rows:
            if None in row or None in row.values():
                raise ValueError(f"CSV 第 {rows.line_num} 行列数错误")
            try:
                row["date"] = date.fromisoformat(row["date"])
            except ValueError:
                pass  # 保留原始值供合法性检查记录异常
            row["volume"] = row["volume"] or None
            row["closed"] = row["closed"].lower() in ("true", "1")
            yield DailyBar(**row)


def run(args):
    service = MarketService()
    symbol = args.asset.upper()
    if args.action == "import":
        result = service.import_history(symbol, read_csv(args.file))
    elif args.action == "status":
        result = service.get_status(symbol)
    elif args.action == "anomalies":
        result = service.get_anomalies(symbol)
    else:
        result = service.get_history(symbol, args.start, args.end, args.limit)
        if args.action == "export":
            with args.file.open("x", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=FIELDS, extrasaction="ignore")
                writer.writeheader()
                for row in result:
                    writer.writerow(dict(row, symbol=symbol, closed=True))
            result = {"exported": len(result)}
    print(json.dumps(result, ensure_ascii=False, indent=None if args.json else 2))
    if args.action == "import" and (result.get("INVALID") or result.get("CONFLICT")):
        return 2
    return 0
