# 历史行情管理 · Phase 2.1

## Windows 升级与验收

从项目根目录执行。已有 Phase 1 虚拟环境时，先刷新可编辑安装以包含新子包和迁移 SQL。运行时只用标准库。以下命令由项目使用者执行。

```powershell
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\gold.exe market --help
```

预期 16 项测试通过并显示 OK。测试使用临时库和模拟源，无需密钥。若失败，先保留现有数据库，排查报错。

### 升级本地库

关闭其他写入程序。以下备份命令适用于已有 data/gold.db 的用户，目标文件已存在时请另选文件名。全新安装可直接执行 init。

```powershell
.\.venv\Scripts\python.exe -c "import sqlite3, pathlib; p=pathlib.Path('data/gold-v1-backup.db'); src=sqlite3.connect('file:data/gold.db?mode=ro',uri=True); p.touch(exist_ok=False); dst=sqlite3.connect(p); src.backup(dst); dst.close(); src.close()"
```

确认备份成功后执行以下命令。

```powershell
.\.venv\Scripts\gold.exe init
.\.venv\Scripts\gold.exe init
.\.venv\Scripts\gold.exe market status --json
.\.venv\Scripts\python.exe -c "import sqlite3; db=sqlite3.connect('file:data/gold.db?mode=ro',uri=True); print(db.execute('PRAGMA user_version').fetchone()[0],db.execute('PRAGMA integrity_check').fetchone()[0],db.execute('PRAGMA foreign_key_check').fetchall()); db.close()"
```

预期最后一行是 `2 ok []`。空行情库应返回 count 为 0。v1 已有正式行情保留，口径为空，标为 UNVERIFIED。升级不会凭空生成来源记录。相同版本再次初始化跳过迁移。

## 本地调用

激活环境后可直接使用 gold。默认品种为 XAUUSD。list 和 export 按交易日升序输出，日期范围两端均包含，limit 选最近 N 条。export 只导出正式记录，拒绝覆盖已有文件。

```powershell
gold market import prices.csv --asset XAUUSD
gold market status
gold market list --start 2024-01-01 --end 2024-12-31 --limit 30 --json
gold market anomalies --json
gold market export history.csv
```

CSV 使用 UTF-8，表头如下。示例仅供临时库测试，价格为虚构值，请勿导入真实库。

```csv
symbol,date,source,open,high,low,close,volume,closed,basis
XAUUSD,2024-01-02,EODHD,100,110,90,105,,true,demo
XAUUSD,2024-01-02,AKShare,100,110,90,105,,true,demo
```

closed 为 true 或 1 表示已确认收盘。basis 是双方约定的报价口径标识，须确认现货品种、单位、交易日划分、收盘时区及报价方式一致。无法确认时留空。禁止用期货替代现货。CSV 导入者负责收盘及交易日确认，系统不内置交易日历。

## 存储与交叉验证

1. 统一数据源输出 DailyBar。检查品种、日期、收盘状态、有限正价格、OHLC 关系和可选非负成交量。同批同源同日完全重复只处理一次，冲突则隔离该组。
2. 在同一事务中先写 market_observations，按品种、交易日、来源分别保存标准化 JSON。每次修订追加新版本。非法记录写 market_anomalies，不能覆盖有效来源记录。
3. 所有来源写完后回读各源最近有效版本，允许分批到达。仅有辅助源时保留记录，等待主源。辅助源缺失或口径为空、不同，主源可标为 UNVERIFIED 入库。已有有效辅助记录会继续用于比较。
4. 同口径 OHLC 分别转为 IEEE 754 双精度位模式，逐字段异或。四个结果全为零才算 PASSED。成交量不参与比较。没有相对误差阈值，极小报价差也会触发冲突，转换为同一浮点值的不同文本则视为一致。
5. 任一差异记为 CONFLICT，保存差异字段及双方数值。保留上一条正式行情及其当时的验证状态，新冲突请查 anomalies。后续一致时自动将对应冲突标为 RESOLVED。主源修正保留旧值，辅助源不替代主源。跨来源覆盖会被阻止。
6. 正式行情与来源、异常记录一起提交。记录级 INVALID 或 CONFLICT 令导入退出码为 2，其他有效日期仍可提交。计数分别统计写入动作与验证结果，不可直接相加。文件结构、数据库等操作失败返回 1，事务回滚。

## Python 接口与后续接入

从 gold.market 导入 MarketService、DailyBar、DailySource。MarketService() 默认使用当前目录的 data/gold.db。可选 movement_limit=0.05 表示新增或更新时相对前一条正式收盘价变化达到 5% 即提示，默认关闭，提示不阻止入库。

| 方法 | 用途 |
| --- | --- |
| import_history(symbol, records) | 接收多个来源的 DailyBar 序列 |
| update_market(symbol, primary, reference=None, *, start_date=None, end_date=None) | 调用注入的适配器，首次从 2000-01-01 开始，之后从最新日期向前回查 7 天。更早的缺口需指定日期补录 |
| get_history(symbol, start_date=None, end_date=None, limit=None) | 读取正式行情 |
| get_latest(symbol) | 最近正式记录，空库返回 None |
| get_status(symbol) | 范围、数量、来源、最新收盘价与更新时间 |
| get_anomalies(symbol) | 异常及修正明细，最新记录在前 |

适配器实现 name 和 fetch_daily(symbol, start_date, end_date)，负责代码映射、单位换算、交易日历及收盘确认。源请求均在写事务前完成，任一请求抛错则本轮不写入。模拟调用见 tests/test_market.py。

后续依次接入 EODHD 主源、AKShare 辅助源，再做综合测试。每日定时任务作为独立调用方，最后配置。当前没有在线下载命令或后台任务。
