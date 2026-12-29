# Quote Replay

将采购工作中的清单、分工和回价记录制成可复核的 Agent 测试。面向魔搭 AI 公开赛 2027 课题 8.1 的提案与可执行原型。

**[参赛提案与验收方法](PROPOSAL.md)**　·　已完成两次合成工作区实跑，可离线交叉复判。下一步检验换一批来源后，能否在执行前识别缺证任务。

**第一次接触这个课题请先读 [8.1 课题综述与提案](8.1-课题综述与提案.md)。** 文档从官方案例解释命题，再单独说明这支项目能做什么。

## 一分钟检查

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
- 运行示例复用一份合成清单。通用文档导入、权限隔离、真实反馈式追问和跨来源评测为提案内容。

## 新建本地试跑

组织者在空文件名上运行第一行。向执行者提供第二行命令和 brief、sales、dispatch、mail、submit 这五个操作名，交表内容遵循 brief 里的说明。执行者结束后，组织者运行最后两行保存并验证结果。

```sh
python3 quote_lab.py new run01.json 3 agent01
python3 quote_lab.py call run01.json brief
python3 quote_lab.py pack run01.json > report01.json
python3 quote_lab.py verify report01.json
```

本目录基于 [CardinalWalls/quote-replay](https://github.com/CardinalWalls/quote-replay) 的 e9c69d6 版。代码按 [Apache-2.0](LICENSE) 提供。来源链接及第三方材料各依其许可，本仓库不包含企业原始数据。
