# 按需查询 · Reference

[首页](../README.md) · [智能体入口](../AGENTS.md) · [生成器](../reference.py) · [基础材料](../base/README.md)

在协议根目录运行。只需要 Python 3.10+ 标准库。程序读取本地材料，不发起控制请求。

| 问题 | `python3 -B reference.py` 的选项 | 结果 |
| --- | --- | --- |
| 有哪些主题 | `--topics` | [全仓主题目录](topics.json)，含指南、基础、可选协议、案例、数学语义与研究 |
| 如何实现 Use 2 | `--topic use-v2` | 此主题的正文、材料、相关主题和检查入口。路径相对协议根，相关链接仅用于导航 |
| 基础事件有哪些 | `--catalog` | [操作与案例目录](catalog.json)及[人工速查](OPERATIONS.md) |
| 谁能提交 | `--operation commit` | 所需字段、角色与合规示例的位置 |
| 拒绝时返回什么 | `--case T-09` | 原始输入行及每一步的独立预期。行号从 1 开始 |

[事件](event.schema.json)和[答复](reply.schema.json)模式用于校验解析后的基础对象。先检查原始字节、重复键和整数，再按状态机判断角色、时效与权限。主题目录与基础事件目录独立演进。

本页以外的本目录资料由 `reference.py --write` 生成。改动源文件后检查生成差异并运行 `reference.py --check`。
