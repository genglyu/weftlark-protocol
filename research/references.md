# 织翎协议的参考文献与设计对照

[协议入口](../README.md) · [行为规范 0.2](../SPEC.md) · [来源约束 Scope 1](../profiles/runtime/scope-v1.md)

**0.2 阅读路径**　从[达标、分支覆盖与事前选择](#coverage)看何时可以停止搜索、保留多种方案有什么用。从[代码搜索与泛化](#generalization)区分可表达的方案、搜索方法和实际保留的程序。另见[转笔、程序合成、LLM 工具制作和确定性验证](program-sources.md)。

**先看一个区别。** 技能请求停止，设备确认收到，随后观测到机构停稳。三件事可能发生在三个时刻。任务也可能尚未达标。阅读各协议时，先问它回答的是哪一个问题，再看哪个角色能给出相应的证据。

第 1–23 项按 2026-12-29 的 0.1 与 Scope 1 基线核阅，第 24–52 项按 2027-01-01 的 0.2 可选接入例补充，2027-01-02 增补第 48 项的配对结果和第 53–59 项。早期提交没有逐项记录设计来源。列出的先例供对照，不表示依赖某个项目、实现其接口或通过其认证。符合性依据仍是本仓的规范、字段和案例。

| 要解决的问题 | 相关工作 | 本仓的核对入口 |
| --- | --- | --- |
| 谁能把任务交给技能，任务可以做到哪一步 | [任务、技能与委托](#c1) | 规范 §3 · `C1-02`、`T-23` |
| 求助返回后，什么时候可以继续 | [等待、建议与恢复](#c2) | 规范 §4 · `C2-01`、`C3-01`、`T-37` |
| 谁能让动作生效，旧消息何时失效 | [执行权与时钟](#c3) | 规范 §2、§5 · `C3-02`、`T-02`、`T-36` |
| 已收到、已退出和已达标分别由谁证明 | [完成与证据](#c4) | 规范 §6 · `C4-01`、`C4-03`、`C4-04` |
| 候选耗尽时，怎样排除遗漏或误判 | [程序、真机反馈与验收](#completion) | [逐件验收](../profiles/execution/completion-v1.md) · [合成反例](../profiles/execution/completion-v1-cases.json) |
| 仿真真值、预测、回放能否作为本次测量 | [来源与运行隔离](#scope) | Scope 1 · `S-04` 至 `S-06` |
| 如何在不同实现间重复同一次检验 | [编码与实现工具](#tools) | 规范 §7 · `W-01`、`W-06` |
| 达标后还要不要继续搜，换工况会丢掉哪些办法 | [达标与覆盖](#coverage) | [选择与复测](../examples/learning/coverage.md) · [删去兼顾两端的方案](../checks/test_coverage.py) |
| 想更快学会时，该练什么、该向谁求助 | [能力进步与学习选择](#progress) | [求助后的复核](../examples/learning/achievement.md) · [丢失后再学会](../checks/test_achievement.py) |
| 程序变短、搜索空间变大，各能说明什么 | [代码搜索与泛化](#generalization) | [程序演进](../guides/programs.md) · [已知反例与未见条件](../profiles/learning/comparison-v1.md) |
| 保留哪些差别才足以选方案 | [表征研究与教学模拟](#abstraction) | [世界表征](../profiles/planning/abstraction-v1.md) · [共同方案、压缩损失与不可辨](../checks/test_abstraction.py) |
| 固件赶上控制周期，指令能否按时影响动作 | [代码演进与联合仿真](#co-simulation) | [zLLM 步态案例](co-simulation.md) · [使用前复核](../profiles/execution/use-v2.md) |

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

<a id="coverage"></a>

## 达标、分支覆盖与事前选择

### 当前任务的停止条件

24. Herbert A. Simon，[Rational Decision-Making in Business Organizations](https://www.nobelprize.org/uploads/2018/06/simon-lecture.pdf#page=14)，1978 年诺贝尔纪念讲座，印刷页 356–357。有限理性下可以设定满意水平，找到满足它的选项便结束搜索。对应[达标条件](../examples/learning/coverage.md)中的停止原因。搜索者无权自行放宽任务约定的硬限制。
25. Steven M. LaValle，*Planning Algorithms*，2006，[第 1 章 A criterion](https://www.lavalle.pl/planning/node25.html) 和[第 11 章 Sensors and Information Spaces](https://lavalle.pl/planning/book.pdf#page=288)。先说明怎样算到达目标，再决定是否优化。感知有限时，选法依据可取得的信息。[自我模型](../examples/decisions/self-model.md)据此检查同一方案能否覆盖仍可能的情形。
26. Likhachev、Gordon 与 Thrun，[ARA*](https://papers.nips.cc/paper_files/paper/2003/hash/ee8fe9093fbbb687bef15a38facc44d2-Abstract.html)，NIPS 2003。随着时间增加复用搜索工作、逐步收紧解的次优界。可在[推演](../profiles/planning/forecast-v1.md)中保存已有方案，另列改进预算。算法在其假设下的解质量界不能保证设备响应时间或闭环效果。

### 练习中为什么保留多种做法

27. Lehman 与 Stanley，[Abandoning Objectives: Evolution Through the Search for Novelty Alone](https://pubmed.ncbi.nlm.nih.gov/20868264/)，*Evolutionary Computation* 19(2)，2011。文中的迷宫与双足行走实例表明，沿表面目标改进可能把搜索引向死路。可单列探索名额，行为新颖本身不能通过任务验收。
28. Mouret 与 Clune，[Illuminating Search Spaces by Mapping Elites](https://arxiv.org/abs/1504.04909)，2015。MAP-Elites 按选定的行为描述维度保存不同类型的高质量解。可启发[分支演进](../examples/learning/branches.md)按工况保存互补方法。行为描述和接收方的任务分组可能不同，格子填满也不能推出工况已覆盖。
29. Pierrot 等，[Multi-Objective Quality Diversity Optimization](https://arxiv.org/abs/2202.03057v2)，2022。将每格一份优胜解扩展到每格一组帕累托解。适合作为分工况后再比较速度、耗能等代价的对照。现有分支样例只计算给定批次内的前沿，未实现整套进化算法。
30. Cully、Clune、Tarapore 与 Mouret，[Robots That Can Adapt Like Animals](https://arxiv.org/abs/1407.3501v4)，*Nature* 521，2015。用事先构建的行为集合引导受损后试验。对应[接收方适用性](../examples/learning/adaptation.md)与[参数辨识](../profiles/learning/identification-v1.md)。原构型积累的经验适合生成候选，换装后仍须核实新的身体、反馈和可承受的试验。

### 事后看见好解，事前能否选到

31. John R. Rice，[The Algorithm Selection Problem](https://www.sciencedirect.com/science/article/pii/S0065245808605203)，*Advances in Computers* 15，1976，65–118。区分实例、特征、算法及性能判据。候选不变，选择器也能独立迭代。若选择依据只有事后可见，必须另找可及时获得的特征。
32. Bischl 等，[ASlib](https://arxiv.org/abs/1506.02465v3)，*Artificial Intelligence* 237，2016，41–58，参见[互补求解器及特征开销](https://ada.liacs.leidenuniv.nl/papers/BisEtAl16.pdf#page=7)。单一方法与逐例理想选择可有较大差距。[覆盖算例](../examples/learning/coverage.md)另加按可见信息分组的单选上界，并保留切换、失败和未知。两套记录不能直接互读。
33. Sakcak、Weinstein 与 LaValle，[The Limits of Learning and Planning](https://arxiv.org/abs/2212.00523)，2022 预印本。用信息状态上的转移系统研究给定感知、记忆和任务时需要哪些信息。对应[取证与判别](../examples/decisions/discrimination.md)。本例只检验一个选择时刻的有限表，不声称已经找出多步任务所需的最小记忆。

按事前资格筛列、沿用当前合格方案、复算整个拟留子集，以及把结果分成固定选法、同组单选上界和逐案并集，是本仓为便于复核而选的计算约定。

<a id="generalization"></a>

## 代码搜索与泛化

34. [AXIOMATA FS06 · 双重下降](https://axiomata.cc/fs06/)，v6.1，讲稿第 2–6 幕。演示用 12 个带噪样本和随机傅里叶特征观察插值附近的测试误差。它提供了一个可改变表示和求解方法的教学例子，未检验机器人策略的迁移。
35. Belkin 等，[Reconciling Modern Machine Learning Practice and the Bias-Variance Trade-Off](https://arxiv.org/abs/1812.11118v2)，2019。展示模型复杂度跨过插值阈值后测试误差再次下降的现象。不能从一次拟合零误差或参数数量直接推出新条件表现。
36. Mei 与 Montanari，[The Generalization Error of Random Features Regression](https://arxiv.org/abs/1908.05355v5)，2020 预印本修订版。在特定分布和比例渐近条件下研究随机特征岭回归。有限的教学例、任意程序语法和真实闭环控制都不能直接套用其渐近结论。
37. Padhi、Millstein、Nori 与 Sharma，[Overfitting in Synthesis](https://arxiv.org/abs/1905.07457v3)，2019。研究语法引导的程序合成中，表达力与有限反例上过拟合的关系。对应[行为复核](../profiles/learning/comparison-v1.md)保留已暴露反例并另取未见条件。程序搜索与随机特征回归有不同的假设和评价对象。
38. Ellis 等，[DreamCoder](https://arxiv.org/abs/2006.08381)，2020 预印本。从已解任务抽取可复用的程序抽象，并学习如何引导后续搜索。对应[跨主体共享](../examples/learning/sharing.md)中可传授的求解方法。短程序可能借用了庞大的库，复核应覆盖实际依赖、局部参数和在线开销。

**对 Everything as Code 的启发。** 分别留存作者能调用的程序库与搜索预算、选法、最终制品，以及未参与选择的测试结果。代码短、可复放、对新条件可靠是三项独立主张。以上文献没有给出“搜索空间越大，导出的程序越能泛化”的通则。

<a id="progress"></a>

## 能力进步与学习选择

39. Adrien Baranes 与 Pierre-Yves Oudeyer，[Active Learning of Inverse Models with Intrinsically Motivated Goal Exploration in Robots](https://arxiv.org/abs/1301.4862)，*Robotics and Autonomous Systems* 61(1)，2013，49–73。SAGG-RIAC 依据能力进展选择要探索的目标。对应织翎在有限练习预算下选择下一项任务。论文中的进展量与这里按固定检查项首次通过的计数不同。
40. Sao Mai Nguyen 与 Pierre-Yves Oudeyer，[Active choice of teachers, learning strategies and goals for a socially guided intrinsic motivation learner](https://arxiv.org/abs/1804.06819)，*Paladyn* 3(3)，2012，136–146，2018 年存档于 arXiv。SGIM-ACTS 用各策略的学习进展选择目标、老师和自主探索方式。织翎的[求助算例](../examples/learning/achievement.md)只研究固定求助次数下向谁请教，无法验证何时应当自行探索。

<a id="abstraction"></a>

## 表征研究与教学模拟

41. Grimm 等，[The Value Equivalence Principle for Model-Based Reinforcement Learning](https://proceedings.neurips.cc/paper/2020/hash/3bb585ea00014b0e3ebe4c6dd165a358-Abstract.html)，NeurIPS 2020。相对于指定策略集与函数集比较模型的 Bellman 更新。织翎也先限定用途，有限样本上存在共同达标方案这一判据无法推出价值等价。
42. Huang 等，[Action-Sufficient State Representation Learning for Control with Structural Constraints](https://proceedings.mlr.press/v162/huang22f.html)，ICML 2022，9260–9279。研究部分可观测环境中对控制足够的状态表示。Abstraction 1 可以检查程序或学习模型保留的区别，既不限定学习方法，也不能据此证明表示最小。
43. [Primer · Games](https://primerlearning.org/games)。用少量可调整的规则提出策略问题，例如观察多少次才做判断。借鉴这种呈现方式时，另行设计任务、世界规则、角色和验收。教学实验不能确认设备行为。

<a id="co-simulation"></a>

## 代码演进与联合仿真

**原帖与它回应的挑战**　核阅于 2027-01-01。[步态案例](co-simulation.md)按提交定位评测代码、迭代记录与三个可复查的反例。

44. Zevorn，[用联合仿真迭代步态控制器](https://x.com/zevorn86488/status/2138948906193182928)，2027-01-01。[zLLM Gait，提交 10f2d01](https://github.com/missionhub-oss/zllm/tree/10f2d01cf25f9429ed73275a2faa89aacc8b5723/demos/gait)与[合并请求 #14 的验证说明](https://github.com/missionhub-oss/zllm/pull/14)。编程智能体依据仿真反馈修改 C 控制器，固件通过模拟的设备接口闭环运行。演示中的路线完成、发送时序与真机迁移分别核对。
45. 翁家翌，[Heuristic Learning 真机挑战修订说明](https://x.com/Trinkle23897/status/2138731170716414161)，2026-12-31 UTC。提出两个可分开检验的问题。一项任务需要保留多少世界细节？首次迁移后还需几次真机反馈才能改好？规则要求公开失败、冻结策略并提供独立真机试验。限制神经网络是该挑战的条件，织翎允许程序、学习策略和混合实现。

**同一议题的独立讨论与实验**　以下资料未对上面的步态演示作独立复现。

46. Eric Xu，[启发式的胜利，是归纳偏置的胜利](https://x.com/xleaps/status/2138473442848411762)，2026-12-31。以转笔为例，区分寻找适当假设的能力与用这些假设执行的效率。复用一个紧凑程序前，先列出周期性、对称性和可观测性等假设，再设计能推翻它们的条件。
47. XuyangZz，[Does Heuristic Learning survive Sim-to-Real?](https://xuyangzz.github.io/writing/so101-sim-to-real.html)，2026-12-29，见关节摩擦、标定和重复执行各节及[作者讨论](https://www.reddit.com/r/robotics/comments/1ywt1qd/heuristic_learning_pass_sim2real/)。作者报告 SO-101 真机调整后，移杆往返 30/30，松动立柱上套双环 31/36。两项任务分别计数，不能用调整后的结果代替首次迁移成功率。
48. Jiachen Zeng 与 Xiaoxiao Long，[Applications and Extensions of Heuristic Learning](https://arxiv.org/html/2612.48653v1#S3)，2026，预印本 v1 §3。用任务结果比较多个模块的组合，再在相同输入上替换单个决策。更贴近示范的参考姿势可能更难跟踪。可用于定位单项改善和全程退步为何并存。

    [同文 §7 表 9–10](https://arxiv.org/html/2612.48653v1#S7)报告两版 Panda 规划器各通过 127/128，交集 126，故两版各有一例独自通过。交集上平均求解耗时减少 43.64%，仅有 45 例变快。另一组 H2 对照跟踪误差降低 10.2%，完成数从 150/197 降至 146/197。用[配对复核](../profiles/learning/comparison-v1.md)分开检查完成、按期完成和耗时分布。

**工程先例与时钟边界**

49. Jie Tan 等，[Sim-to-Real: Learning Agile Locomotion For Quadruped Robots](https://arxiv.org/pdf/1804.10332#page=7)，2018，第 7 页。Minitaur 的消融试验分别检验执行器模型和延迟处理对迁移的影响。可借鉴实验设计，结果限于该机器人的学习控制器。
50. Minhyun Cho，[A Modelica-Based Cyber-Physical Simulation Architecture for Firmware-in-the-Loop Testing of Robotic Vehicles](https://pretalx.com/amfc-2026/talk/PBC7AQ/)，American Modelica and FMI Conference 2026，报告摘要。用 FMI 3.0 连接车辆模型和在 QEMU 中运行的 ArduPilot 固件。与 zLLM 可比较同步方式，不能据此推断两者接口兼容。
51. Modelica Association，[FMI 3.0.2](https://fmi-standard.org/docs/3.0.2/) §4，及 PX4 [Gazebo Classic · Lockstep](https://docs.px4.io/main/en/sim_gazebo_classic/index#lockstep)。前者描述子模型的通信点和独立推进，后者给出传感器输入、控制输出与仿真步进的具体次序。同步步进仍需单列传输和执行延迟。
52. QEMU，[TCG Instruction Counting](https://www.qemu.org/docs/master/devel/tcg-icount.html)，开篇与虚拟时钟说明。指令计数可以推进虚拟时钟，无法由此推出目标芯片每条指令的实际耗时或最坏执行时间。

<a id="completion"></a>

## 程序、真机反馈与验收

以下数字来自各团队的报告，未在本仓复现。项目演示、作者的定量试验、源码中的分支与织翎的合成用例分别取证。

53. 翁家翌，[Beating Neural Nets with Code，机器人补记与案例表](https://github.com/Trinkle23897/beating-neural-nets/blob/03d967bee58caa0905c6925443251a72d97fabfd/beating-neural-nets.md#L334-L380)，2027-01-02 快照。汇集 8 组移动和 14 组操作演示，含使用神经网络的方案。把首次迁移、看到真机日志后改代码的轮数、冻结后的复测分开，避免把演示段数当作尝试总数。
54. Yutian Zhang 团队，[S10 + PiPER 真机表及控制分工](https://github.com/Ytydt-Reuz/heuristic-learning-s10piper/blob/71750141d71f65c1417335d97cf8d5ebb892d70f/README.md#L43-L59)。操作者提供速度指令，程序控制运动。未据真机反馈调参时，30° 上下坡各 10/10，20 cm 上下台阶各 0/10。迁移结论要限定到工况和负责的子任务。
55. Hongyu Ding 团队，[LaViRA × RSI 项目与评测](https://hongyuding.site/awesome-lavira/#bench)、[视频简介](https://www.bilibili.com/video/BV15r2UzaEUs/)和[公开代码分层](https://github.com/Darkness-hy/ultra-lavira-code/blob/ebb6a6e76be060b5dbccfde507083554f8e8fa59/README.md#L36-L49)。项目展示六种机体，另在一台双臂 Piper 上报告六项任务各十次，合计 50/60，其中插笔 10/10，插试管 6/10。评测列有在线视觉和语言模型，主任务代码大小无法代表全部运行开销。见[两次零计数的读法](program-sources.md#counts)。
56. XuyangZz，[SO-101 套环与扶正](https://github.com/XuyangZz/xuyangZz.github.io/blob/10e0d7823ec680666616a00d71391c1ff4ccc266/projects/so101-ring-stack.md#L108-L152)，2026-12。套偏也可产生正确高度。作者在 13 组困难仿真中加入分段复核和重试，成功从 4 组增至 12 组，假成功从 2 次降到 0 次。另有底座翘起和旧图复用的真机记录。选择[证据来源](../examples/decisions/feedback.md)须说明能排除哪种误判。
57. Piriyakulkij、Lehrach、Ellis 与 Murphy，[AgentOWL](https://arxiv.org/abs/2602.02799v3)，2026-11。部分 Atari 游戏中的分层技能与抽象世界模型共同学习。对照[表征复核](../profiles/planning/abstraction-v1.md)时应分别测量技能选择和模型预测。
58. Koehler 等，[Playing ZendoWorld](https://arxiv.org/abs/2607.08233v2)，2026-11。交互式视觉归纳任务中，受测视觉语言模型设计的实验按作者信息增益指标弱于随机生成场景。[主动取证](../examples/decisions/discrimination.md)要检验新增观测能否改变判断。此例没有直接评测机器人。
59. Zhang、Zhao、Yang、Foerster、Clune 等，[Hyperagents](https://arxiv.org/abs/2603.19461v2)，2026-11。报告改进程序的方法本身也可演进和跨任务迁移。织翎可将诊断工具、反例生成方法与执行程序分别[交付](../profiles/learning/authoring-v1.md)，采纳仍由独立接收方决定。

## 如何复核与维护

从本目录执行以下命令，先读题目，再比较请求、返回码、写入和最终结论。以下命令只展开本仓离线材料。

```sh
python3 -B conformance.py --list
python3 -B conformance.py --scope --list
python3 -B conformance.py --case C3-02 --emit
python3 -B conformance.py --case C3-02 --expect
```

新增条目请给出可定位的版本、章节或提交，注明比较的决策和不能直接迁移的条件。若条目引出新行为，另行评审规范、字段和独立编写的正反案例。文献本身不改变已有预期值。
