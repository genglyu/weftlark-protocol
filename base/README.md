# 基础回放 · Base

[首页](../README.md) · [行为规范](../SPEC.md) · [角色与信息流](../guides/flow.md) · [数学语义](../FORMAL.md)

独立实现从 [SPEC.md](../SPEC.md) 开始。对每行事件分别核对字段、角色、当前状态、期限和答复。所有时间用十进制纳秒字符串表示。测试写入仅发往模拟设备。

| 材料 | 用途 |
| --- | --- |
| [wire.json](wire.json) | 基础操作的字段、角色和返回值。可配合[事件速查](../reference/OPERATIONS.md)阅读 |
| [suite.json](suite.json) | 独立预期和原始输入。包含解析后会丢失信息的错误行 |
| [输入和执行维度](dimensions.md) · [dimensions.json](dimensions.json) | 传感输入和执行轴可有不同维数。检查容量、序号和限幅 |

从协议根运行 `python3 -B conformance.py --case C4-01 --expect`。查看最后一行的 `outcome` 和 `code`，再看[设备回执与验收](../guides/getting-started.md)。
