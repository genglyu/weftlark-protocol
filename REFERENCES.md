# 织翎协议的参考文献与设计对照

[协议入口](README.md) · [行为规范 0.2](SPEC.md) · [来源约束 Scope 1](SCOPE.md)

2026-12-30 新增独立的[可执行策略与代码演进资料](PROGRAM_SOURCES.md)，覆盖转笔案例、程序合成、LLM 工具制作和确定性验证。下文保留此前的控制与协作对照。

**先看一个区别。** 技能请求停止，设备确认收到，随后观测到机构停稳。三件事可能发生在三个时刻。任务也可能尚未达标。阅读各协议时，先问它回答的是哪一个问题，再看哪个角色能给出相应的证据。

这是一份资料性对照，核阅于 2026-12-29。基线为 0.1 和可选的 Scope 1。早期提交没有逐项记录设计来源，以下条目记录本次实际核阅的先例与可借鉴之处。文中没有追溯性地声称依赖某个项目、实现其接口或通过其认证。符合性依据仍是本仓的规范、字段和案例。

| 要解决的问题 | 相关工作 | 本仓的核对入口 |
| --- | --- | --- |
| 谁能把任务交给技能，任务可以做到哪一步 | [任务、技能与委托](#c1) | 规范 §3 · `C1-02`、`T-23` |
| 求助返回后，什么时候可以继续 | [等待、建议与恢复](#c2) | 规范 §4 · `C2-01`、`C3-01`、`T-37` |
| 谁能让动作生效，旧消息何时失效 | [执行权与时钟](#c3) | 规范 §2、§5 · `C3-02`、`T-02`、`T-36` |
| 已收到、已退出和已达标分别由谁证明 | [完成与证据](#c4) | 规范 §6 · `C4-01`、`C4-03`、`C4-04` |
| 仿真真值、预测、回放能否作为本次测量 | [来源与运行隔离](#scope) | Scope 1 · `S-04` 至 `S-06` |
| 如何在不同实现间重复同一次检验 | [编码与实现工具](#tools) | 规范 §7 · `W-01`、`W-06` |

<a id="c1"></a>

## 任务、技能与委托

**调度、接单和写入分属三个决定。** 工作分派到某台机器人之后，执行端还要核对能力、版本、环境、范围与有效期。

1. Sutton, Precup & Singh. [Between MDPs and semi-MDPs](https://doi.org/10.1016/S0004-3702%2899%2900052-1). *Artificial Intelligence* 112, 181–211, 1999，参见 [option 的定义](https://ics.uci.edu/~dechter/courses/ics-295/winter-2018/papers/Sutton-Precup-Singh-AIJ99.pdf#page=6)。用起始集合、策略和终止条件描述跨多个时间步的行为。织翎允许本地技能自主推进，并单独约束写入时限与验收证据。实现可以是固定程序。
2. Open Robotics. [Open-RMF · Task Dispatching](https://github.com/open-rmf/rmf_demos/blob/28853320c0288df4462ba018c39e74ef2f253edd/README.md#task-dispatching-in-open-rmf)。调度者比较车队报价，决定授予谁。该过程适合放在 `delegate` 之前。织翎 0.1 从单一资源的受理开始，不规定竞价、路径协调或多资源原子分配。
3. VDA. [VDA 5050 v2.1.0，2025 年 1 月](https://www.vda.de/dam/jcr%3Af0c9c019-1506-4dee-998a-e92723fbf025/VDA5050-V2p1p0.pdf#page=14)，参见订单中已释放与待释放的路段、图 6–7 及 §6.10.6。路线上已知的后续部分不一定获准执行。映射时保留订单和更新号，另行判断资源代次。订单扩展本身不能扩大本代动作范围。
4. Biggs, Perron & Loretz. [ROS 2 Actions · Goal States / Cancel Goal](https://design.ros2.org/articles/actions.html#goal-states)，2020-05 修订。分开描述目标受理、反馈、取消中和终态。适配时保留目标标识。`CANCELING` 可以提示开始收尾，`CANCELED` 仍需结合设备证据才能判断资源能否交还。
5. Foote & Purvis. [ROS REP 103 · Units / Coordinate Frame Conventions](https://github.com/ros-infrastructure/rep/blob/11ca24a41f31480dfb9562ba99f2a5b93d3ebda5/rep-0103.rst)。进入控制环前先确定单位和坐标约定。例如弧度转整数毫弧度还涉及舍入及量程，适配器须对照能力版本检查精度，不能只替换标签。

<a id="c2"></a>

## 等待、建议与恢复

**谁来提出建议与谁能批准恢复，是两件事。** 对比 `C2-01` 和 `C3-01`。相同的建议在撤销之后到达，后者就不能恢复原行动。

6. Ren 等. [Robots That Ask For Help: Uncertainty Alignment for Large Language Model Planners](https://proceedings.mlr.press/v229/ren23a.html). CoRL 2023，PMLR 229，661–682。KnowNo 研究规划器在何种不确定性下应求助。它可用于上游决定何时发出 `ask`。织翎规定求助之后的时限和复核，不要求具体模型，也不继承论文的统计保证。
7. A2A Project. [Agent2Agent Protocol v0.3.0 · TaskState 与多轮交互](https://a2a-protocol.org/v0.3.0/specification/)。`input-required` 用于挂起任务并等待补充输入。接入时可将请求与答复关联到同一任务，仍要核对请求号、目标、环境和期限。`advise` 只进入复核，恢复需要建议之后的新观测。
8. BehaviorTree.CPP 4.11. [Reactive and Asynchronous behaviors · StatefulActionNode](https://www.behaviortree.dev/docs/tutorial-basics/tutorial_04_sequence/)。开始、后续推进和中断回调适合组织技能的局部流程。中断回调可以触发收尾，物理退出要等执行端能够确认。
9. Nav2 · Jazzy. [RecoveryNode](https://docs.nav2.org/jazzy/configuration_and_development/configuration_guide/core_servers/bt_plugins/controls/RecoveryNode/)。恢复子节点成功后，主任务可以在有限次数内重试。织翎另有等待截止时间。即便还有重试次数，`C2-03` 的逾期建议也失效。复核通过后还须提交新候选。

<a id="c3"></a>

## 执行权与时钟

**授权检查应延伸至仍能阻止旧命令生效的位置。** 比较 `C3-02` 的提议后撤销、`C3-04` 的重连和 `T-02` 的延迟提交。三者分别检验权属、连接和观测是否仍有效。

10. Boston Dynamics. [Spot SDK 5.2.0 · Lease Service](https://dev.bostondynamics.com/docs/concepts/lease_service)，参见指令携带的资源、epoch、序列及使用结果。它展示了资源服务如何拒绝过时的控制凭据。织翎将连接 `epoch`、委托 `generation` 和候选 `seq` 分开，另查观测期限。0.1 不提供分布式租约服务。
11. ros2_control · Jazzy. [Controller Manager / Resource Manager](https://control.ros.org/jazzy/doc/getting_started/getting_started.html)。读硬件状态、更新控制器、写命令的分工有助于确定检查位置。若驱动后端还会排队，控制器完成一次更新无法证明旧命令已从队列撤回。
12. PX4 v1.16. [Offboard Mode](https://docs.px4.io/v1.16/en/flight_modes/offboard)，参见外部控制信号和失联处置。可借鉴独立监测发送方是否仍在工作的方式。活跃信号不能刷新织翎观测的采样时间。飞控的具体频率和失联动作也不能直接套用于其他设备。
13. Tully Foote. [ROS 2 · Clock and Time](https://design.ros2.org/articles/clock_and_time.html)，参见时钟类型和时间跳变。回放时钟可以跳变。织翎要求同一资源的受信处理时刻单调，用采样区间的下界衡量剩余寿命。跨时钟换算由适配器给出依据，`C3-07` 检查映射缺失。

<a id="c4"></a>

## 完成与证据

**先说明每个状态由谁观察，再决定它能支持什么结论。** 同一个任务允许出现 `phase=closed` 且 `outcome=unknown`。手部例子 `H-01` 检查了控制指令之外的持握证据。

14. MAVLink. [Command Protocol · Command ACK / Long Running Commands](https://mavlink.io/en/services/command.html)。受理回执可能仅说明系统会尝试执行，长任务还可以报告进度。映射时记录原始返回码。`C4-01` 和 `C4-04` 分别检验命令回执不能证明目标达成、收尾回执不能证明资源已退出。
15. OPC Foundation. OPC 40010-1 *OPC UA for Robotics, Part 1*，[§7.16 任务控制状态机](https://reference.opcfoundation.org/specs/OPC-40010-1/7.16)与[§7.17 就绪子状态机](https://reference.opcfoundation.org/specs/OPC-40010-1/7.17)。程序执行状态、程序指针位置和可再次启动条件可以分别表达。映射到织翎需额外说明停止之后的测量和验收规则，不能直接把 `Ready` 写成目标成功。
16. PLEXIL Group. [PLEXIL Reference · Node Conditions](https://plexil-group.github.io/plexil_docs/PLEXILLanguage/PLEXILReference.html)，参见 `InvariantCondition` 与 `PostCondition`。持续条件和结束条件需要分别核验。织翎的 `violation` 在本代持续有效，末端读数达标也不能抹去历史违反。
17. ros2_controllers · Jazzy. [Joint Trajectory Controller · Actions / Preemption](https://control.ros.org/jazzy/doc/ros2_controllers/joint_trajectory_controller/doc/userdoc.html)。路径与目标容差是两个可分开的验收维度。轨迹的成功结果还需结合任务定义理解，例如目标关节到位并不能单独证明物体仍在手中。

<a id="scope"></a>

## 来源与运行隔离

18. ASAM. [Open Simulation Interface 3.5.0 User Guide](https://www.asam.net/fileadmin/Standards/OSI/ASAM_OSI_User-Guide_v3.5.0.html)，参见 Ground truth、Sensor view 和 Sensor data。用传感器模型的输出和场景真值分开描述仿真。Scope 1 进一步限定在线用途，预测只可建议，真值和历史回放限外部分析。这里借用概念，未规定使用 OSI 消息。
19. W3C. [PROV-DM · The PROV Data Model](https://www.w3.org/TR/2013/REC-prov-dm-20130430/)，2013-04-30 推荐标准，§5.1.3–4、§5.2、§5.3.3。可把一次运行记为活动，把输入、测量和报告记为实体，并标明活动与主体的关联。这种溯源适合事后复查。在线接收方仍须检查环境、运行号和来源。`S-03` 检查内部任务键完全相同时的跨运行拒绝。

<a id="tools"></a>

## 编码与实现工具

20. T. Bray 编. [RFC 8259 · JSON](https://www.rfc-editor.org/rfc/rfc8259.html)，2017-12，§4、§6、§8.1。参考对象成员、数值互操作范围及 UTF-8。织翎进一步拒绝重复键和未声明字段，并把纳秒编码为十进制字符串。`W-01` 特意跨越常见的二进制浮点连续整数范围。
21. [JSON Lines](https://jsonlines.org/) 的三项格式约定与 N. Williams 的 [RFC 7464 · JSON Text Sequences](https://www.rfc-editor.org/rfc/rfc7464.html#section-2.2)，2015-02。织翎使用每行一个 JSON 对象的约定。RFC 7464 编码器还会添加记录分隔符 `0x1E`，两种格式不能原样互换。

以下两项是实现与测试方法的参考。它们不参与协议版本协商，独立实现也无需安装这些工具。

22. Rysana. FTLC 0.5.4，[Agent 编译与结构化诊断](https://github.com/rysana-os/ftlc/blob/7773ef165f5602d729ad668c44235d5949c898c5/docs/agents.md)、[构建期数据检查](https://github.com/rysana-os/ftlc/blob/7773ef165f5602d729ad668c44235d5949c898c5/plugins/data/example.cpp)与[量纲示例](https://github.com/rysana-os/ftlc/blob/7773ef165f5602d729ad668c44235d5949c898c5/plugins/si/example.cpp)。建议在本地修改技能时缩短编译反馈，将静态单位和常量错误定位到声明位置。插件属于独立实验，能力匹配、时限、撤销与测量检查仍须在运行时执行。
23. Anomaly. Blood，提交 [9ead517d](https://github.com/anomalyco/blood/tree/9ead517d7f63b5e1d267e46b50eb316628a2579b/pkg/verify)。参考[显式服务依赖](https://github.com/anomalyco/blood/blob/9ead517d7f63b5e1d267e46b50eb316628a2579b/docs/guide/effects.md)、[逐步符合性检查](https://github.com/anomalyco/blood/blob/9ead517d7f63b5e1d267e46b50eb316628a2579b/pkg/verify/conform.blood)和[差分测试](https://github.com/anomalyco/blood/blob/9ead517d7f63b5e1d267e46b50eb316628a2579b/pkg/verify/compare.blood)。适合把时钟与设备作为可替换输入，在相同事件序列上逐步比较状态和写入。有分歧时保留失败类别并缩短反例。随机抽样通过只代表抽到的轨迹，不能写成对所有交错的证明。

## 如何复核与维护

从本目录执行以下命令，先读题目，再比较请求、返回码、写入和最终结论。以下命令只展开本仓离线材料。

```sh
python3 -B conformance.py --list
python3 -B conformance.py --scope --list
python3 -B conformance.py --case C3-02 --emit
python3 -B conformance.py --case C3-02 --expect
```

新增条目请给出可定位的版本、章节或提交，注明比较的决策和不能直接迁移的条件。若条目引出新行为，另行评审规范、字段和独立编写的正反案例。文献本身不改变已有预期值。
