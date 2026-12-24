# PriceTrendSimulationSystem

**行情走势模拟推演系统**从政治、经济和金融事件出发，推演不同情景下的价格走势。第一版聚焦黄金（`XAUUSD`，美元/金衡盎司），默认推演未来一年。

> **当前进度**　项目处于设计阶段。仓库目前仅包含文档，尚无可安装或运行的程序。开发计划见 [设计文档第 2 章](doc/DESIGN.md#2-开发阶段)。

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

导入后续实际行情后，可按预测批次查看价格误差、方向准确率和区间覆盖率。

## 本地使用计划

系统计划在 Windows、macOS 和 Linux 上本地运行。Codex、DSH 等外部 Agent 通过命令行和 JSON 读写数据并完成推演。用户通过浏览器查看走势图。第一版不内置大模型 API。

### 命令行示例

以下命令为接口草案，尚不可执行。`gold forecast context` 用于读取推演所需的信息。Agent 完成分析并生成 `forecast.json` 后，再通过 `gold forecast import` 导入结果。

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

# 行情
gold market import prices.csv

# 评估
gold evaluate

# 启动界面
gold serve
```

## 设计文档

[DESIGN.md](doc/DESIGN.md) 记录了开发阶段、事件与品种的关系、因果推演流程、数据结构及第一版验收标准。
