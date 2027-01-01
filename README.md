# 织翎协议 · Weftlark Protocol

[第一次接入 · Start here](GETTING_STARTED.md) · [开发路线图与贡献方式](ROADMAP.md) · [MIT License](LICENSE)

**0.2 · 离线互操作草案**　[信息流与控制权](FLOW.md) · [行为规范](SPEC.md) · [字段定义](wire.json) · [一致性样例](suite.json) · [检查工具](conformance.py) · [参考文献与设计对照](REFERENCES.md)

织翎约定一项技能何时可以自主推进，何时应暂停和求助，谁能让动作生效，以及用哪些证据验收和交还资源。任务板位于系统外部。技能可以由固定程序、反馈控制器、学习策略或它们的组合提供。内部层数、开发语言、传输方式和训练过程由实现者选择。

**织翎首先是一套协议。** 以本仓库中可观察的行为、数据含义和反例作为互操作依据。第三方可以独立实现，按所支持的基础版本及可选约定分别声明符合范围。官方 Rust 框架提供一种推荐实践。它的类型、调用顺序、插件形式和进程布局不构成协议要求。

## 选择入口

| 你要做什么 | 从这里开始 | 可以得到什么 |
| --- | --- | --- |
| 理解一次控制权交接 | [四个案例](GETTING_STARTED.md) · [信息流](FLOW.md) | 解释为什么设备已经回执，任务仍然是未知 |
| 复核数学性质 | [模型、公式与边界](FORMAL.md) · [Lean 证明](formal/) | 检查任意有限路径的写入次序、撤销与验收条件，复现同刻反例 |
| 为设备编写适配器 | [操作速查表](reference/OPERATIONS.md) · [独立实现](#从一个可复核的分歧开始) | 核对每个操作的字段、角色和可重放轨迹 |
| 让智能体查接口 | [AGENTS.md](AGENTS.md) · [短索引](llms.txt) · [机器目录](reference/catalog.json) | 每次只读一个操作或一条原始案例 |
| 检查解析后的对象 | [输入模式](reference/event.schema.json) · [答复模式](reference/reply.schema.json) | 发现缺项、额外字段和越界值。执行许可仍由状态机判断 |

```sh
python3 -B reference.py --operation commit
python3 -B reference.py --case T-09
```

尝试解释第二条轨迹第 5 行。消息有完整字段，提出提交的角色却是 `advisor`。执行端应返回 `wrong_role`，保持 `write: null`。参见[结构、权限与效果的区别](GETTING_STARTED.md#怎样读机器资料)。

## 按问题查阅

<details>
<summary>任务、控制权与可执行策略</summary>

[从一次动作看信息流](FLOW.md)给出职责图、完整的基础事件对照和成员替换时序。可跟踪同一条建议在撤销前后怎样得到不同结果，也可以从一笔写入反查观测、方案、组合、运行和版本。

[可选的人机交互](INTERACTION.md)区分只读查看、提出建议、在推演中改选和现场接管。人和程序可以指向同一决定，受理和执行各自复核。

[用代码演进技能](PROGRAMS.md)推荐让人或编程智能体把可检查的策略、参数和反例交给技能持有者。程序、训练及混合路线共用同一接口。[研究资料](PROGRAM_SOURCES.md)从 365 字节转笔实验对照机器人程序合成、学习、验证与部署的相关工作。

[联合仿真研究](REFERENCES.md#co-simulation)与 [zLLM 步态案例](CO-SIMULATION.md)讨论如何从固件时序、电气约束和动作衔接中找到值得保留的模型细节。

[基本动作与组合规则](ROUTINES.md)给出 Heuristic Learning 的一种可执行交付形式。局部按条件选择动作，收到写入记录后，分别用传感观测核对执行和效果。[夹持样例](routine-example.json)可在无在线模型时逐步回读。

</details>

<details>
<summary>设备发现、组件生命周期与最终写入</summary>

[独立扩展接入指南](EXTENSIONS.md)从提供一个端口开始，串起成员变化、能力组合、最终使用与退出，附[单轴与联合工位端口文件](extension-ports.json)。

[维度与组合](DIMENSIONS.md)按资源声明独立的感知和执行空间。0.2 不规定全局轴数、感知通道数或名称长度上限。字段和观测检查已更新，0.1 消息须显式拒绝。

[能力发现与组合 Capability 1](CAPABILITY.md) 在锁定版本前，将驱动接口、标称与已验证工作域、基础行为和已选记忆匹配到应用需求。[光学工作台端口示例](optical-ports.json)给出通道顺序、安装几何、信号缺失、原子写入和验收约定。`python3 -B conformance.py --capability --list` 列出组合、拒绝和歧义案例。

[能力清单的版本管理 Capability Set 1](CAPABILITY-SET.md)记录本机各版对外提供什么，分开比较本地前驱与异构来源。`python3 -B test_capability_set.py --emit` 导出新增、保留、更新、重新定义和主动退役同时出现的样例。

[首次写入与监督 Use 1](USE.md) 分开记录候选在期限内、启动条件仍成立、实际写入与后续监督。`python3 -B conformance.py --use --list` 查看时钟、撤销、缺证和延迟案例。

[使用前的连续证据与保护 Use 2](USE2.md) 把每项持续依赖的观测区间、检查到使用的保护保证和不可撤回的写入事实分开。指定 Use 2 的接收方拒绝 Use 1 输入。`python3 -B conformance.py --use2 --list` 查看授权中断、目录迟报、覆盖空窗与保护期限案例。

[组件生命周期 Component 1](COMPONENT.md) 规定软件服务从等待依赖到就绪、停止接收调用和清理的顺序。同名替换须重新绑定，清理失败保留责任。可用[离线轨迹](component-cases.json)对照。

[成员热插拔 Membership 1](MEMBERSHIP.md) 允许随时增减机器人和独立扩展，只撤销依赖丢失实例的组合，另行核实退出。`python3 -B conformance.py --membership --list` 查看加入、排空、替换和占用保留案例。

[联合触发和逐项退出](JOINT.md)对照两种不同的[工位端口](joint-ports.json)，给出从时钟映射、连续性、完整许可到逐成员与共享场地退出证明的复核方法。

</details>

<details>
<summary>同伴感知与多资源询问</summary>

[只读同伴观测](PEER.md)从两个相似工位出发，分清邻车看到了谁、哪一个位置受到约束、有哪些共同来源，以及什么情况下必须保留多个候选。附[端口](peer-ports.json)和[消息样本](peer-example.json)。

[异步互助](ASSISTANCE.md)用[一次两车换料](assistance-example.json)说明邻车读到标签之后，如何分别核对料盒保管、独立动作、工单结果和通道归还。附[跨段反例](test_assistance.py)。

[多资源共同询问与公平性](INQUIRY.md)用[三组两时隙样本](inquiry-example.json)核对部分暂留、共同读取和逐端退出。同一批观测可以支持“看到了目标”，仍无法证明“只有一件”。跨批另计每个主体的等待和漏单。下游占用另查[工位历史](inquiry-station.json)。

[帮对方重新看见](VISIBILITY.md)把回答、建议让路、领单、停稳、退出和原机复采分开。附[匹配副本的删点记录](visibility-view.json)及[从任务核对 Use 2 起点](visibility-starts.json)的独立样本。

</details>

<details>
<summary>来源、版本锁与运行隔离</summary>

[来源约束 Scope 1](SCOPE.md) 是 0.2 的可选扩展。它区分仿真执行、物理执行和各次独立运行，限制推演、历史回放和仿真真值可以产生的作用。使用 `python3 -B conformance.py --scope --list` 查看配套案例。

[版本锁 Lock 1](LOCK.md) 是依赖 Scope 1 的可选扩展。行为版本和运行绑定分别按内容锁定。配套的[通信边界与替换判据](TRANSPORT.md)说明换成 ROS 2、消息队列或进程内调用时应当保留哪些事实。装载检查独立运行，每行一份清单与安装记录。

```sh
python3 -B conformance.py --lock --case L-01 --emit
python3 -B conformance.py --lock -- ./my-preflight
```

</details>

<details>
<summary>观测、能力边界与技能切换</summary>

[按需观测 Sampling 1](SAMPLING.md)区分采样选择、高层求助、采样区间、可用时刻、实际使用与最迟有效干预。用 `python3 -B conformance.py --sampling --list` 查看延迟、失效与回退案例。

[取证与判别](DISCRIMINATION.md)给出采样与补救的接入例。分别核对可见历史、取证路径、观测能否区分不同决策、失去后续路径时的保护与退出。

[自我模型与能力边界](SELF-MODEL.md)比较多个方案。先找所有情形下都可用的同一方案，再看哪些分歧能靠观测解决，哪些需要补算、改方案或求助。[独立算例](test_self_model.py)覆盖观测重叠、任务精度变化、求解缺证和范围内排除。

[连续控制与技能切换 Transition 1](TRANSITION.md)在同一委托内检查继续反馈、切换候选和恢复余量。独立咨询不改变基础求助与写入规则。`python3 -B conformance.py --transition --list` 可查看跨拍案例。

</details>

<details>
<summary>内部推演、世界表征与预测复核</summary>

[内部推演 Forecast 1](FORECAST.md)允许将解析模型、仿真器和世界模型用于决策前比较或中途复核。每条分支只产生预测。用 `python3 -B conformance.py --forecast --list` 查看推演检查案例。

[世界表征与决策复核 Abstraction 1](ABSTRACTION.md)用同一起点下的候选结果检验摘要是否足以选出达标方案，区分信息压缩损失与原始观测不可辨。用 `python3 -B test_abstraction.py --emit` 查看可交换的反例。另见[表征研究与教学模拟](REFERENCES.md#abstraction)。

[为问题选择推演方法](METHODS.md)说明怎样按误差范围和剩余时间决定是否需要精算。滑台几何与串行作业共用一条判断规则，推演方法和选择器都可以独立演进。

[动作预测与实测核对 Residual 1](RESIDUAL.md)把动作前的预测与实际写入、回执和可比观测关联。用 `python3 -B conformance.py --residual --list` 查看预测成立、矛盾和证据不足的边界。

</details>

<details>
<summary>程序交付、行为演进与跨主体共享</summary>

[工作区交付 Authoring 1](AUTHORING.md)让编程智能体自行制作工具、提出知识假设和局部技能方案。接收方核对原始委托、当前选择与交付的实际内容。交付不授予控制权。用 `python3 -B conformance.py --authoring --list` 查看案例。

[学习记录 Learning 1](LEARNING.md)跟踪经验怎样改变默认行为。它把候选、独立复测和采纳或回退分开，允许保留多条探索分支。Git 是可选存储。用 `python3 -B conformance.py --learning --list` 查看选择与回滚案例。

[行为迭代的配对复核 Comparison 1](COMPARISON.md)展开计划与报告，按已知回归和未见条件逐组计算旧能力、新收益、时序和开销。可用 `python3 -B test_comparison.py --emit` 导出示例，或用 `python3 -B test_comparison.py -- ./my-selection-checker` 核对实现。

[集群怎样共享经验](SHARING.md)从代为观察、代做、传授技能讲到传递设计方法和共同练习。目录示例复用已有来源记录，说明怎样按需取件、发现分歧和比较接收方的学习成本。

[求助后的能力进步](ACHIEVEMENT.md)用固定检查项区分首次通过、恢复、退步与缺证。用 `python3 -B test_achievement.py --emit` 导出四轮练习，参见[内在动机和选择帮手](REFERENCES.md#progress)。

[接收方怎样核对适用性](ADAPTATION.md)给出能力范围、工况、参数和推演差异的接入例，区分补测、拟合、高层复核与当前动作的保护。

[技能参数的本机辨识 Identification 1](IDENTIFICATION.md)分离共享算法、本机参数与独立见证。先冻结拟合结果，再复核新观测。用 `python3 -B test_identification.py -- /path/to/reader` 比较[成功与冻结反例](identification-cases.json)。

[构型切换与分支演进](BRANCHES.md)用腕部相机和快拆夹爪区分可共享程序、本地参数及当前遮挡。另给出按任务选择下一轮练习候选的示例。用 `python3 -B test_branches.py -- /path/to/reader` 核对单批与多轮输入。

[按任务达标与保留互补方案](COVERAGE.md)约定何时可以结束搜索，怎样核对缩减分支后的实际损失。用 `python3 -B test_coverage.py --emit` 导出逐案都有解、事前却无法同时兼顾的反例。参见[有限理性、质量多样性与算法选择](REFERENCES.md#coverage)和[代码搜索与泛化](REFERENCES.md#generalization)。

[练习中的成果交换](EXCHANGE.md)区分各自练习、继续交流和带着共同练习的成果断开通信。用 `python3 -B test_exchange.py -- /path/to/reader` 核对来源、收件及继承的预算。

[从当前状态补救原任务 Recovery 1](RECOVERY.md)保留原目标、全程约束和剩余预算。一次尝试失败后，依据新现场选择新计划或已核准的补救流程。[证据选择示例](RECOVERY-EVIDENCE.md)说明何时值得再测，何时需要事前记录。用 `python3 -B test_recovery.py -- /path/to/reader` 核对[跨尝试回放](recovery-cases.json)。

[个体与集合学习 Collective 1](COLLECTIVE.md) 规定同构复用、镜像适配、多来源合并及成员组合的独立复测。用 `python3 -B conformance.py --collective --list` 查看案例。[工业 AGV 应用约束](INDUSTRIAL.md)规定默认使用确定性行为树，迭代能力需经独立人工审核后才能使用。

</details>

此仓库只发布规范及符合性材料。[官方推荐框架](https://github.com/genglyu/weftlark-framework)是一个使用方。其他实现可以独立读取本仓库，不需要安装官方框架。两个仓库独立发布，接入时请固定协议提交。

本项目原创规范文本、检查程序与配套案例按 [MIT 许可](LICENSE)提供。转载或分发时保留版权和许可声明。原论文、外链项目、商标及第三方素材遵循各自的权利说明。MIT 许可不构成设备安全认证。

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

- 从协议仓根目录运行 `python3 -B -m unittest discover -s .` 检查规范样例和检查器。用 `conformance.py` 或各专题脚本的 `--` 入口另外检查实际适配器。逐行对读拒绝重复字段、漏行、多行和类型错置，忽略对象字段顺序。读端自测、跨实现对读、原实验复现分别记录。
- `VERSION` 标识行为和回放格式。依赖方应锁定明确提交，并记录自己通过的用例版本。更新协议提交后重新运行全套测试。
- 影响既有输入含义、允许写入的条件、结果语义或必填字段的变更需要新协议版本。0.x 期间版本精确匹配。向既有语义补充反例可在同版本增加用例。
- 提交协议改动时同时给出行为文字、字段、正常轨迹和能推翻错误实现的轨迹。预期值独立编写，不从待测实现导出。

## For implementers

[Related protocols, research and engineering references](REFERENCES.md) explain the comparisons behind this review and the limits of each mapping.

The [specification](SPEC.md) defines a bounded delegation, assistance and revalidation, a single final writer per resource, and evidence-based completion. [wire.json](wire.json) declares closed input and output records. [suite.json](suite.json) contains named frames and explicit expected decisions. Use `--case C2-01 --emit` and `--expect` to obtain raw lines without interpreting the fixture format. All times are decimal nanosecond strings. Each trace starts with a fresh adapter. The checker compares one JSON reply per line including simulated writes. No framework, network service, specific control algorithm or learning system is required.
