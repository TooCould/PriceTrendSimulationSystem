"""SQLite 连接与初始化。"""

import sqlite3
from contextlib import contextmanager
from importlib.resources import files
from pathlib import Path

DEFAULT_DB = Path("data/gold.db")


@contextmanager
def connect(path: Path = DEFAULT_DB, *, create: bool = False):
    """默认仅打开已有文件，成功时提交，异常时回滚并关闭连接。"""
    if create:
        path.parent.mkdir(parents=True, exist_ok=True)
    mode = "rwc" if create else "rw"
    db = sqlite3.connect(f"{path.resolve().as_uri()}?mode={mode}", uri=True)
    try:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        with db:
            yield db
    finally:
        db.close()


def initialize(path: Path = DEFAULT_DB) -> None:
    with connect(path, create=True) as db:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == 2:
            return
        if version not in (0, 1):
            raise sqlite3.DatabaseError(f"不支持的数据库版本 {version}")
        # executescript 会先提交待处理的事务，因此在脚本内部开启事务。
        scripts = ["schema.sql", "market_v2.sql"][version:]
        schema = "\n".join(files("gold").joinpath(name).read_text(encoding="utf-8")
                           for name in scripts)
        db.executescript("BEGIN IMMEDIATE;\n" + schema)
