# 织翎命名与开发规范 · Contributing

[首页](README.md) · [行为规范](SPEC.md) · [路线图](ROADMAP.md) · [智能体入口](AGENTS.md) · [框架贡献指南](https://github.com/genglyu/weftlark-rust/blob/main/CONTRIBUTING.md)

**先确定谁需要同意这项改变。** 如果两个独立实现会对同一条输入给出不同的解释、权限或结果，先在 `weftlark-protocol` 写清规则和反例。类型、包、调度、绑定和安装方式在相应的[实现仓库](README.md#选择实现)维护。第三方可以自由组织代码。互操作由所选版本的行为和数据决定。

For a new interoperability rule, propose the observable behavior, version, fields and two independently judged traces here. Use [the topic index](reference/topics.json) to locate the sources. Keep implementation choices in the framework. Run the commands below from this repository.

## 实现仓的命名

协议仓固定为 `weftlark-protocol`。项目维护的语言实现按 `weftlark-<language>` 命名，语言名采用小写 ASCII 简称，例如 `rust`、`cpp`、`python`。[`weftlark`](https://github.com/genglyu/weftlark) 维护项目总入口、理论与总体路线。仓库名与包的安装名、命名空间和技能标识分别维护。Rust 的 Cargo 包与 Python 的导入名均可为 `weftlark`。第三方作者可沿用自己的组织与包名。

独立发行的实现维护自己的构建、文档、测试和协议版本锁。随宿主语言一起构建的薄绑定可以在宿主仓内分目录维护。跨实现对读显式列出版本和工具依赖。协议不反向引入任何语言实现。

## 内容放在哪里

| 要贡献的内容 | 位置 | 评审时先问 |
| --- | --- | --- |
| 所有基础实现共享的状态机与材料 | [SPEC.md](SPEC.md)、[base/](base/README.md) | 最小读端是否必须理解它 |
| 可独立选择和声明版本的约定 | [profiles/](profiles/README.md) 下的 `runtime`、`execution`、`planning`、`learning` | 双方怎样选定版本，缺支持或证据时怎样处理 |
| 在特定情境中组合多项约定 | [examples/](examples/README.md) 下的 `cooperation`、`decisions`、`learning` | 哪些阈值、分工或输入只属于此例 |
| 接入步骤、应用要求和研究依据 | [guides/](guides/README.md)、[research/](research/README.md) | 适用范围和引用能否查到，实验结论有何限制 |
| 数学语义和机械证明 | [FORMAL.md](FORMAL.md)、[formal/](formal) | 假设、结论、未覆盖部分及反例是否明确 |
| 独立核对和索引 | [checks/](checks/README.md)、[reference/](reference/README.md) | 能否发现回归，能否从源材料重建索引 |

根目录保留项目治理文件、规范与数学入口、版本和两个命令。现有主题能解释的内容直接补在该主题。新增分组时在对应分区首页说明分类依据。新顶层职责须同时修改首页、此表与[目录检查](checks/test_layout.py)。生成材料、现场日志和工作笔记不放根目录。

## 一个概念如何命名

用“写入前连续保护”举例。第一次出现给出中文含义和英文正式名 **Use 2**，后文保持同名。选短、能区分相邻责任的名词。一个概念只设一项主文档，其他地方用链接。避免用开发时间、作者、`new`、`final` 或某个实现语言命名概念。

| 层次 | 写法 | 示例 |
| --- | --- | --- |
| 主题 ID | 仓内唯一，ASCII 小写字母开头，单词用短横线连接。与路径分开维护 | `use-v2`、`self-model` |
| 可选协议 | 英文名加正整数版本。文件名以 `-vN` 收尾，N 无前导零 | `Capability Set 1` → `capability-set-v1.md` |
| 指南、案例、研究 | 直接使用主题 ID。案例内部的格式号由该例解释 | `routine.md` 示例中的 Routine 1 |
| 数据文件 | 与正文同目录，同名 `.json` 放字段表，按用途附加 `-cases`、`-example`、`-ports` 等。每份只归属一个主题 | [use-v2.json](profiles/execution/use-v2.json)、[use-v2-cases.json](profiles/execution/use-v2-cases.json) |
| Python 检查 | 模块用 `snake_case`，新增测试用 `checks/test_<topic>.py`。共享检查和已有命令名在生成器中显式映射 | `checks/test_use2.py`、`checks/test_capability_set.py` |
| 报文字段与操作 | 新增名称用英文小写 `snake_case`，动作取动词，量写清单位和时钟，布尔量要能回答单一问题 | `commit`、`sampled_ns`、`max_step` |

根入口 `SPEC.md`、`FORMAL.md` 的 ID 为 `spec`、`formal`。基础版共用 `base/wire.json`、`base/suite.json`。新增主题在所属分区首页给出一个问题和直接链接，正文以一级标题开头。新可选协议还要有可独立运行的检查入口。共享映射见 [reference.py](reference.py)。同一主题迁移位置时保留 ID 并更新引用。

## 报文名、逻辑名和身份

- **报文按字面处理。** [基础 token](SPEC.md) 是区分大小写的非空 ASCII 串，允许字母、数字、下划线、点和短横线。`wrist-left` 与 `wrist_left` 是两个不同的 token。不要自动转大小写、翻译、替换分隔符或丢弃前导内容。各语言的枚举名称由适配器显式映射。基础 `*_ns` 是十进制字符串。
- **应用命名建议。** 公开复用的逻辑名可以按 `组织.用途.位置` 分段，例如 `acme.camera.wrist-left`。在本地明确命名域、所有者和冲突处理。操作用独立的接口名，例如 `acme.capture-frame`。不同逻辑名可以使用同一接口。点号不产生层级权限。上述偏好不缩小协议的可用 token 集合。
- **热插拔必须识别实例。** 更换左腕相机可沿用逻辑名，[Component 1](profiles/runtime/component-v1.md) 的实例须重新分配。按 [Membership 1](profiles/runtime/membership-v1.md) 复核成员和实际依赖。旧实例的未退出责任仍归旧实例，旧调用不能转到新设备。名称、内容摘要和成功匹配都不授予写入权。

## 版本和变更

| 变化 | 处理方式 |
| --- | --- |
| 基础输入含义、必填字段、允许写入的条件或结果解释改变 | 新基础版，更新 `VERSION`、规范、字段、正反轨迹和生成物。0.x 期间精确匹配 |
| 仅某项可选约定不兼容 | 为该项明确新版本和选择规则。如 [Use 1](profiles/execution/use-v1.md) 与 [Use 2](profiles/execution/use-v2.md)，旧记录缺少的证明保持未知 |
| 同一规则下补反例、改导航或移动文件 | 保留行为版本。原案例 ID 与预期保持可追溯。说明路径变更和复验范围，依赖方更新所锁定的提交 |
| 技能代码、模型、参数或适用条件变更 | 用 [Learning](profiles/learning/learning-v1.md) 和 [Lock](profiles/runtime/lock-v1.md) 追溯候选、来源和复测，按变更更新 `revision`、`context` 或能力契约。Git 提交只记录内容 |
| 重新连接、改派或换一拍 | 按对应规则分别使用连接 `epoch`、委托 `generation` 和候选 `seq`。保留资源、任务与实例身份。不可复用旧许可 |

版本号不表示“更优”。收窄原承诺要标明退役范围。比较时仍需分别报告保留任务的退步、未知与被移除项。

## 从提议到合并

1. 写出最小可观察分歧。明确参与方、前提、事件次序、时钟、失败与未知。先在正文和字段表说明改变了哪条规则。
2. 编写一组只改变关键条件的正反例。覆盖证据缺失、越权或过期中适用的情形。独立写出预期，保留原始输入和首个差异。区分建议、写入、回执、效果、验收与退出。
3. 涉及已证明性质时，同步检查[数学定义、假设和负对照](FORMAL.md)。涉及其他实现时，在同一批输入上分别回放。示例数据使用可公开的合成材料，注明许可和证据范围。
4. 更新导航、智能体入口与受影响的命令。用下列命令生成并复核。评审生成差异后先发布协议提交，再由使用方更新固定版本。报告运行过的检查及未测范围。

```sh
python3 -B reference.py --write
python3 -B reference.py --check
python3 -B conformance.py --lint
python3 -B -m unittest discover -s .
git diff --check
```

[检查指南](checks/README.md)给出跨实现验证方法。目录检查会发现重复 ID、无主材料、断开的本地路径和未被发现的测试。名称是否准确、行为是否兼容、证据是否独立仍由评审判断。

## 路径迁移

从平铺目录迁入分区时，基础协议保持 0.2。`SPEC.md`、`FORMAL.md`、`conformance.py`、`reference.py` 仍在根。直接读取旧文件的程序需要调整路径。

| 原位置 | 现位置 |
| --- | --- |
| `wire.json`、`suite.json` | [base/wire.json](base/wire.json)、[base/suite.json](base/suite.json) |
| `USE2.md`、`use2-cases.json` | [profiles/execution/use-v2.md](profiles/execution/use-v2.md)、[use-v2-cases.json](profiles/execution/use-v2-cases.json) |
| `PEER.md`、`PROGRAMS.md`、`REFERENCES.md` | [examples/cooperation/peer.md](examples/cooperation/peer.md)、[guides/programs.md](guides/programs.md)、[research/references.md](research/references.md) |
| `test_peer.py` | [checks/test_peer.py](checks/test_peer.py)，从协议根运行 `python3 -B -m unittest checks.test_peer` |

优先用 `python3 -B reference.py --topic use-v2` 或读取 [topics.json](reference/topics.json) 定位文件。脚本按 `document`、`assets`、`checks` 取路径，按 `related` 找关联主题。`related` 表示文内链接，不能推断安装依赖。保留原始版本才能重放历史资料。
