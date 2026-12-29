# Quote Replay

**同一张九行表，什么时候该判错、判对，什么时候只能先核实？** 这是为魔搭 AI 公开赛 2027 课题 8.1 开发的采购工作空间原型。

[项目提案与三种判法](PROPOSAL.md) · [90 个同源变体的复算结果](audit171.json) · [两条实跑轨迹](两次实跑.json) · [课题介绍](8.1-课题综述与提案.md)

## 用公开采购单检查评分规则

程序只依赖 Python 3.9+ 标准库，下载需 curl 7.71+。首次运行从 Hugging Face 下载 [Workspace-Bench-Lite 中文第 171 题](https://huggingface.co/datasets/Workspace-Bench/Workspace-Bench-Lite) 的 10 份采购单和元数据。原作归 [Workspace-Bench 团队](https://github.com/OpenDataBox/Workspace-Bench) 所有，数据遵循其来源条款，未打包分发。[固定版本与 SHA-256](source171.json)用于检查原件，变体均在内存构造。

```sh
python3 audit_orders.py runs/171 --fetch
python3 audit_orders.py runs/171
```

第二行可离线运行，也可以把目录换成原始任务的 171 目录。程序比较逐单照抄和分组汇总，只对供应商、行数和金额作检查。校准数据来自一题，不能用它估计模型正确率。

## 离线复核合成环境的实跑记录

在这个目录执行，使用 Python 3.9 以上版本，无需账户、网络或额外依赖。

```sh
python3 -m unittest -v
python3 quote_lab.py verify 两次实跑.json
python3 quote_lab.py audit 两次实跑.json
python3 quote_lab.py demo
```

第一条检查基础程序。第二条从归档逐次重建工具反馈和评分，两份记录应当都可复算。第三条对调交表后复判，并模拟输入缺失。第四条单独验证八个手写测试例。重新评分与手写测试均不计为模型实跑。

## 内容和边界

- [原型说明](原型说明.md) 讲解原始判分器，文件 fixtures.json 为人工构造的业务数据。
- quote_lab.py 提供环境与评分。两次实跑.json 是两名独立上下文的 Codex 执行者的工具调用、输出、交付内容及逐项评分。每人尝试一次，用 13 次调用，预算各 18 次。不能确定精确模型快照与采样参数，不能据此推算模型的总体表现。
- 新任务使用 new 命令创建，并用 call 读写。执行者仅使用公开的任务指令和工具界面。当前依靠约定隔离，正式评测需将任务管理、答案与评分文件放在执行者无权直接读取的独立环境中。
- 运行示例复用一份合成清单。当前的文件导入只适配上述公开题格式。通用文档导入、权限隔离、真实反馈式追问和跨来源评测为提案内容。

## 通过 DataFlow-Agent 的沙箱接口复核

将上游库下载到旁边，检出测试版本。适配器从该版本只加载经过哈希核对的独立接口文件，无需安装框架或调用模型。

```sh
git clone https://github.com/OpenDCAI/DataFlow-Agent.git ../DataFlow-Agent
git -C ../DataFlow-Agent checkout 137ded4fd3dae5eed50fa54b64991c13c677b3e3
python3 bridge.py ../DataFlow-Agent
```

预期两条轨迹共 26 条观察与存档相符。测试还核对分项得分、结束标记、第二个会话的状态与重置后的起点。这不能证明已跑通上游生成算子、执行器或训练流程。

## 新建本地试跑

组织者在空文件名上运行第一行。向执行者提供第二行命令和 brief、sales、dispatch、mail、submit 这五个操作名，交表内容遵循 brief 里的说明。执行者结束后，组织者运行最后两行保存并验证结果。

```sh
python3 quote_lab.py new run01.json 3 agent01
python3 quote_lab.py call run01.json brief
python3 quote_lab.py pack run01.json > report01.json
python3 quote_lab.py verify report01.json
```

本目录基于 [CardinalWalls/quote-replay](https://github.com/CardinalWalls/quote-replay) 的 e9c69d6 版。代码按 [Apache-2.0](LICENSE) 提供。来源链接及第三方材料各依其许可，本仓库不包含企业原始数据。
