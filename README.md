# Quote Replay

**一条报价少了，该扣分吗？金额对了，能通过验收吗？**

Quote Replay 用四组纯合成的采购任务，检验评分程序能否随采购分工、规格变更和供应商回价更新判断。每个场景都从相同的基础清单生成，输出逐行错误和有效报价依据。

毛巾的规格从 40×70 cm 改到 40×80 cm。新旧报价都是 12 元，引用旧单据的金额也能对上。这个例子检查交付物能否追溯到当前有效的报价。

## 一分钟复现

Python 3.9 及以上，仅依赖标准库。无需模型、API 密钥或网络。

```sh
python3 replay.py demo
python3 -m unittest -v
```

下面固定四份回填表，分别在四种工作状态下评分。玻璃杯 B 的报价始终有效，枕套 C 始终由另一人负责。

| 回填表中对毛巾 A 的处理 | base 原始清单 | reassigned 改派他人 | revised 已改规格 | requote 新规格已回价 |
| --- | --- | --- | --- | --- |
| 引用原报价 Q1 | 通过 | 失败 | 失败 | 失败 |
| 省略 A | 失败 | 通过 | 失败 | 失败 |
| 标为待确认 | 失败 | 失败 | 通过 | 失败 |
| 引用新报价 Q4 | 失败 | 失败 | 失败 | 通过 |

`reassigned` 和 `revised` 分别从 `base` 出发，只改动一个条件。`requote` 在 `revised` 的基础上增加一条有效报价。原规格下 Q1、Q2 均可接受，调整结果行序也不影响判定。

## 给一个 Agent 布置任务

```sh
mkdir -p runs
python3 replay.py task revised > runs/task.json
```

仅向执行者提供生成的 `task.json` 和下述任务说明。保留评分程序、其他场景和参考答案用于独立验收。

> 你是 buyer 指定的采购员。按顺序应用 updates 中的变更，只提交当前分派给你的商品，每项恰好一行。报价必须同时匹配行号和当前规格。若多条有效，可任选其一。若没有有效报价，标记为待确认。输出 JSON 数组，每行包含 line、status、quote、cents。已报价的 status 为 quoted，quote 填报价 ID，cents 填整数分。待确认的 status 为 needs_confirmation，quote 和 cents 均填 null。

将交付物保存为 `runs/answer.json` 后执行以下命令。

```sh
python3 replay.py score revised runs/answer.json
```

返回的 `issues` 列出错误行及原因，`evidence` 给出当前规格和可采纳的报价。退出码 0 表示验收通过，1 表示未通过，2 表示命令或输入格式有误。

## 复现一次金额正确、依据过期的错误

```sh
python3 replay.py reference base > runs/original.json
python3 replay.py score base runs/original.json
python3 replay.py score requote runs/original.json
```

第二次评分预期返回 1。A 行报错 `invalid_quote_for_current_spec`，对应证据为 `40x80cm` 与 `Q4: 1200`。这说明只核对金额会漏掉一次错误引用。

## 验证范围

[样例数据](fixtures.json) 全部人工构造。[测试](test_replay.py) 覆盖分工、规格、报价来源、等价解、重复行及任务重置等条件。上表由确定性样例生成，未运行模型，不代表 Agent 的实测成绩。当前原型验证最终交付物，后续将接入工具调用记录、分步环境反馈与轨迹回放。
