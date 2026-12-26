# PriceTrendSimulationSystem

**行情走势模拟推演系统**从政治、经济和金融事件出发，推演不同情景下的价格走势。第一版聚焦黄金（`XAUUSD`，美元/金衡盎司），默认推演未来一年。

> **当前进度**　Phase 1 已通过 Windows 本地测试。Phase 2.1 历史行情管理代码待验收。已有数据库请先阅读[升级与验收步骤](doc/MARKET.md)。真实数据源与每日调度尚未接入。

## 本地安装与验收

在项目根目录打开 PowerShell，使用 Python 3.11 或更高版本。项目使用 Python 自带的 `sqlite3`，无需安装数据库服务或 SQLite 命令行工具。以下步骤使用独立虚拟环境，无需激活或修改 PowerShell 执行策略。

### 1. 安装与环境检查

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -c "import sqlite3; print(sqlite3.sqlite_version)"
.\.venv\Scripts\gold.exe --help
```

预期显示 SQLite 版本号，帮助中列出 `init`、`assets` 和 `market`。安装时 pip 可能联网获取构建工具。程序运行只依赖 Python 标准库。

### 2. 自动化测试

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

预期最后显示 `OK`。测试使用临时数据库，覆盖版本升级、持久化、事务回滚、事件影响隔离、行情交叉验证、CSV 及 CLI 输出。

### 3. 初始化本地数据库并验证接入

数据库路径相对于**运行命令时的工作目录**。请始终从项目根目录运行，避免在不同目录创建多份数据库。首次初始化会创建 `data/gold.db`，再次初始化应保留原有记录。

```powershell
.\.venv\Scripts\gold.exe init
.\.venv\Scripts\gold.exe init
.\.venv\Scripts\gold.exe assets list
.\.venv\Scripts\python.exe -m gold assets list --json
.\.venv\Scripts\python.exe -c "import sqlite3; db=sqlite3.connect('file:data/gold.db?mode=ro', uri=True); print(db.execute('PRAGMA integrity_check').fetchone()[0]); print(sorted(r[0] for r in db.execute('SELECT name FROM sqlite_master WHERE type=?', ('table',)))); db.close()"
```

全新库应只有一个品种 `AST-001`（`XAUUSD`，黄金，贵金属，美元/金衡盎司）。最后一条命令只读检查数据库，预期输出如下。

```text
ok
['assets', 'event_impacts', 'events', 'market_anomalies', 'market_data', 'market_observations']
```

## 一次推演如何进行

以美联储议息为例。会议前，Agent 记录市场预期，判断当前金价已反映多少预期。随后，Agent 分别推演决议符合预期、加息幅度高于或低于预期等情景，为每条路径生成关键日期和对应金价。

决议公布后，Agent 将实际结果与原先预期对照，更新事件状态和对黄金的影响判断，再沿用仍然适用的因果关系开展下一轮推演。系统保留每次预测的快照，方便事后与真实行情对照。

## 如何读图

| 图表元素 | 含义 |
| --- | --- |
| 历史实线 | 已导入的实际金价 |
| 当前时间分隔线 | 历史行情与未来推演的分界，所有情景从同一实际价格出发 |
| 基准预测线 | 基准情景下各关键节点之间的连线 |
| 上下参考线及阴影 | 同一时刻，已推演情景中最低价到最高价的范围 |
| 事件节点 | 点击查看关联事件、因果关系及预测依据 |

第一版用直线连接相邻预测节点，不模拟逐日波动。阴影只覆盖已推演的情景，不表示统计置信区间，实际价格可能超出该范围。

系统计划在 Phase 1 建立日线行情表，在 Phase 2 支持下载现货黄金历史日线、导入 CSV，并通过操作系统定时任务每日更新已收盘行情。停机期间缺失的行情会在下次更新时补齐。具体方案见[设计文档第 11.4 节](doc/DESIGN.md#114-日线行情与每日更新)。

获取后续实际行情后，可按预测批次查看价格误差、方向准确率和区间覆盖率。

## 本地使用计划

系统计划在 Windows、macOS 和 Linux 上本地运行。Codex、DSH 等外部 Agent 通过命令行和 JSON 读写数据并完成推演。用户通过浏览器查看走势图。第一版不内置大模型 API。

### 命令行示例

以下示例假设已激活虚拟环境。Phase 2.1 提供初始化、品种查询及本地行情管理。其余命令为后续接口草案。`gold forecast context` 用于读取推演所需的信息。Agent 完成分析并生成 `forecast.json` 后，再通过 `gold forecast import` 导入结果。

```bash
# 初始化
gold init

# 事件管理
gold events list
gold events show EVT-001
gold events import events.json
gold events update event.json

# 品种与事件影响
gold assets list
gold impacts list --asset XAUUSD
gold impacts import impacts.json

# 因果关系
gold relations list
gold relations import relations.json

# 推演
gold forecast context --asset XAUUSD
gold forecast import forecast.json
gold forecast latest
gold forecast history

# 计划接入的在线行情
gold market download --asset XAUUSD --start 2000-01-01
gold market update

# 本地历史行情
gold market status
gold market list --asset XAUUSD --limit 30
gold market import prices.csv
gold market export history.csv
gold market anomalies

# 评估
gold evaluate

# 启动界面
gold serve
```

## 设计文档

[DESIGN.md](doc/DESIGN.md) 记录了开发阶段、事件与品种的关系、因果推演流程、数据结构及第一版验收标准。
