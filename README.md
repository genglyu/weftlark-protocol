# 织翎协议 · Weftlark Protocol

[织翎总入口](https://github.com/genglyu/weftlark) · [第一次接入 · Start here](guides/getting-started.md) · [开发路线图](ROADMAP.md) · [命名与开发规范](CONTRIBUTING.md) · [MIT License](LICENSE)

**0.2 · 离线互操作草案**　[信息流与控制权](guides/flow.md) · [行为规范](SPEC.md) · [字段定义](base/wire.json) · [一致性样例](base/suite.json) · [检查工具](conformance.py) · [参考文献与设计对照](research/references.md)

织翎约定一项技能何时可以自主推进，何时应暂停和求助，谁能让动作生效，以及用哪些证据验收和交还资源。任务板位于系统外部。技能可以由固定程序、反馈控制器、学习策略或它们的组合提供。内部层数、开发语言、传输方式和训练过程由实现者选择。

**织翎首先是一套协议。** 以本仓库中可观察的行为、数据含义和反例作为互操作依据。第三方可以独立实现，按所支持的基础版本及可选约定分别声明符合范围。官方 Rust 框架提供一种推荐实践。它的类型、调用顺序、插件形式和进程布局不构成协议要求。

## 选择实现

| 仓库 | 使用场景 |
| --- | --- |
| [weftlark-rust](https://github.com/genglyu/weftlark-rust) | 官方推荐的 Rust 实现，`no_std` 控制核心和可选组件 |
| [weftlark-cpp](https://github.com/genglyu/weftlark-cpp) | 独立 C++ 对照、CMake 接入和离线回放 |
| [weftlark-python](https://github.com/genglyu/weftlark-python) | Python 原型、独立读取器、仿真接入及跨语言复核 |

各仓单独发布。比较实现时，先核对各仓 `git rev-parse HEAD:protocol` 的输出及实际支持的扩展版本。协议检查工具用 Python 标准库编写，不依赖以上任何实现。

## 从问题选择入口

| 我想知道 | 先看 | 然后查 |
| --- | --- | --- |
| 指令发出后，怎样确认执行和结果 | [四个案例](guides/getting-started.md) | [接入指南](guides/README.md) · [信息流](guides/flow.md) |
| 桌面上已找不到下一件，整单完成了吗 | [逐件目标验收](profiles/execution/completion-v1.md) | [真机案例与反例](research/references.md#completion) |
| 旧记录无法判定，怎样组合多拍观测 | [多拍补证](profiles/execution/evidence-window-v1.md) | [主动取证](examples/decisions/discrimination.md) |
| 动作和验收都改过，怎样看出误判和退步 | [交叉复核](profiles/learning/cross-review-v1.md) | [交付与反例](guides/programs.md) |
| 独立实现必须遵守什么 | [基础规范](SPEC.md) | [字段和回放](base/README.md) · [核对实现](checks/README.md) |
| 如何接入可替换设备、切换技能或共享经验 | [可选协议](profiles/README.md) | [应用案例](examples/README.md) · [只读同伴观测](examples/cooperation/peer.md) |
| 哪些性质已有证明，设计依据是什么 | [数学语义与边界](FORMAL.md) | [Lean 证明](formal) · [研究对照](research/README.md) |
| 智能体如何只读取一个主题或一条轨迹 | [AGENTS.md](AGENTS.md) · [短索引](llms.txt) | [离线查询](reference/README.md) · [主题目录](reference/topics.json) |
| 怎样贡献新内容 | [命名与开发规范](CONTRIBUTING.md) | [路线图](ROADMAP.md) · [验证方法](checks/README.md) |

从协议仓根运行以下命令。第一条返回指定主题的材料，后两条对照基础操作与反例。

```sh
python3 -B reference.py --topic use-v2
python3 -B reference.py --operation commit
python3 -B reference.py --case T-09
```

查看 `T-09` 第 5 行。消息有完整字段，提出提交的角色却是 `advisor`。执行端应返回 `wrong_role`，保持 `write: null`。参见[结构、权限与效果的区别](guides/getting-started.md#怎样读机器资料)。

## 从一个可复核的分歧开始

`C2-01` 和 `C3-01` 使用相同的复核建议。前者经过新观测、恢复和写入检查，后者在回包之前已经撤销。逐行比较输入和期望输出，可以看到同一建议为何不能恢复旧的控制权。

```sh
python3 -B conformance.py --lint
python3 -B conformance.py --list
python3 -B conformance.py --case C2-01 --emit
python3 -B conformance.py --case C3-01 --expect
```

实现一个从标准输入读取 JSON Lines、逐行输出决定的适配器。将程序路径和参数放在 `--` 后，工具为每个案例启动新进程。检查器只用 Python 3.10+ 标准库，可一次检查一个案例或整组案例。

```sh
python3 -B conformance.py --case C2-01 -- ./my-adapter
python3 -B conformance.py -- ./my-adapter
```

`--lint` 只验证材料的结构。完整回放还会要求正例确实产生写入，检查拒绝原因、当前代次、状态、结束原因、目标结论和被提交的轴值。通过这些合成案例只能说明所测接口在这些轨迹上的行为一致。真实平台仍需核实写入路径、时间来源、测量独立性和物理退出条件。

## 维护约定

- `VERSION` 标识基础行为和回放格式。0.x 精确匹配。可选协议分别选定版本。实现者应锁定具体提交并记录所通过的案例。
- [命名、升版与开发流程](CONTRIBUTING.md)说明新材料放在哪里、怎样维护主题 ID 和独立预期。使用旧文件路径的项目请先看[路径迁移](CONTRIBUTING.md#路径迁移)。
- [官方推荐框架](https://github.com/genglyu/weftlark-rust)独立发布。第三方实现可直接使用本仓库，无需安装框架。

## For implementers

[Related protocols, research and engineering references](research/references.md) explain the comparisons behind this review and the limits of each mapping.

The [specification](SPEC.md) defines a bounded delegation, assistance and revalidation, a single final writer per resource, and evidence-based completion. [wire.json](base/wire.json) declares closed input and output records. [suite.json](base/suite.json) contains named frames and explicit expected decisions. Use `--case C2-01 --emit` and `--expect` to obtain raw lines without interpreting the fixture format. All times are decimal nanosecond strings. Each trace starts with a fresh adapter. The checker compares one JSON reply per line including simulated writes. No framework, network service, specific control algorithm or learning system is required.

[Start here](guides/getting-started.md) · [Find an extension](profiles/README.md) · [Query one topic or trace](reference/README.md) · [Contribute](CONTRIBUTING.md)

本项目原创规范文本、检查程序与配套案例按 [MIT 许可](LICENSE)提供。转载或分发时保留版权和许可声明。论文、外链项目、商标及第三方素材遵循各自的权利说明。MIT 许可不构成设备安全认证。
