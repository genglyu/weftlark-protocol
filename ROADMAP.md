# 协议开发路线图

[织翎总体路线](https://github.com/genglyu/weftlark/blob/main/ROADMAP.md) · [跨实现兼容范围](https://github.com/genglyu/weftlark/blob/main/COMPATIBILITY.md)

[首页](README.md) · [第一次接入](guides/getting-started.md) · [设计依据](research/references.md) · [框架路线图](https://github.com/genglyu/weftlark-rust/blob/main/ROADMAP.md)

**0.2 基线**　[基础规范](SPEC.md)给出单资源确定性回放。委托、求助与复核、最终写入、结果与交还可以独立检查。可选约定按用途组合。以下是开发优先级与验收建议。提议进入规范及对应案例后才改变符合要求。

现有[主题目录](reference/README.md)给出每个主题的源文件、关联材料和检查入口。遵循[仓库分工与命名规则](CONTRIBUTING.md)。语言支持和发布方式见[框架路线图](https://github.com/genglyu/weftlark-rust/blob/main/ROADMAP.md)。协议按可观察结果验收独立实现。

## 近期 · 降低独立实现的接入成本

| 工作 | 验收依据 |
| --- | --- |
| 在[可选协议索引](profiles/README.md)上补全带版本的支持矩阵 | 每项列出输入、输出、依赖、未支持时的回答和最小测试命令。独立实现能只跑基础版 |
| 为跨实现差异提供可移植的最小轨迹 | 比较第一次分歧，包含拒绝原因、模拟写入和最终状态，保留时钟及原始来源 |
| 明确版本变更影响 | 在旧版和候选版上各跑同一批案例，分别列出语义变化、仅新增覆盖和仍缺的证据 |
| 核对实现与[数学模型](FORMAL.md)的对应关系 | 为每个基础操作给出投影，含先到期再拒绝的情况。将屏障、交还、换代与验收联立检查。保留无法投影的最小反例 |

## 随后 · 让组合失效可以追溯

1. **软件组件和设备分开退出。** 将 [Component](profiles/runtime/component-v1.md)、[Membership](profiles/runtime/membership-v1.md) 与 [Use](profiles/execution/use-v2.md) 放进一份连续记录。共享依赖失效时仅阻止受影响的路径。清理失败、晚到回执与旧代占用都应可追溯。
2. **从询问走到联合验收。** 对照 [Inquiry](examples/cooperation/inquiry.md) 与 [Peer](examples/cooperation/peer.md)。覆盖单侧启动、同源转发、撤销后重试和矛盾证据。缺一方证明时不能宣称双方都已退出。
3. **扩展动作衔接案例。** 将保持、可改期、实际接令和下一段入口分列。用两端可行但中间不可行的例子检查错误的时间区间推断。

为每个正例配一个仅改变关键事实的反例，用两个独立读取器重放。无法跨实现复核的部分保留为研究资料。

## 研究方向 · 可迁移的技能与世界模型

- [对照复测](profiles/learning/comparison-v1.md)同时记录挽回、退步、未判定、算力和练习次数。区分成员替换、本机重标定和行为变更。
- 对[世界表征](profiles/planning/abstraction-v1.md)保留能让两个方案交换优先次序的工况。结合[联合仿真](research/co-simulation.md)分别冻结控制器、环境和判据，标明部署时可用的输入。
- 接入第三方规划器和编程智能体时，验证建议、离线复核、采纳和执行各自的权限。更换作者或实现语言不应改变相同轨迹的判定。

## 怎样提出协议变更

说明两个现有实现可能在哪一帧给出不同答案。提交行为文字、字段约束、独立预期、正反案例，注明影响基础版还是某项扩展。用[检查器](conformance.py)对读。改变已有输入含义、允许提交的条件或必填字段时按[版本规则](README.md#维护约定)更版。协议仓不要求官方 Rust 类型、特定通信中间件或仿真器。
