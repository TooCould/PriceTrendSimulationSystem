import argparse
import csv
import json
import sqlite3
import sys

from .database import DEFAULT_DB, connect, initialize
from .market import cli as market_cli


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="gold", description="行情走势模拟推演系统")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="初始化或升级本地数据库")
    market_cli.register(commands)
    assets = commands.add_parser("assets", help="品种管理")
    actions = assets.add_subparsers(dest="action", required=True)
    listing = actions.add_parser("list", help="列出已注册品种")
    listing.add_argument("--json", action="store_true", help="输出 JSON 数组")
    args = parser.parse_args(argv)

    try:
        if args.command == "init":
            initialize()
            print(f"数据库已就绪 {DEFAULT_DB.resolve()}")
            return 0

        if not DEFAULT_DB.is_file():
            print("未找到数据库，请先运行 gold init", file=sys.stderr)
            return 1
        if args.command == "market":
            return market_cli.run(args)
        with connect() as db:
            rows = db.execute("SELECT id, symbol, name, category, unit FROM assets ORDER BY symbol")
            records = [dict(row) for row in rows]
        if args.json:
            print(json.dumps(records, ensure_ascii=False))
        else:
            print("ID\t代码\t名称\t类别\t单位")
            for record in records:
                print(*record.values(), sep="\t")
        return 0
    except (OSError, sqlite3.Error, ValueError, csv.Error) as exc:
        print(f"操作失败 {exc}", file=sys.stderr)
        return 1
