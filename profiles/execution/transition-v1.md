# 连续控制与技能切换 Transition 1

[基础行为](../../SPEC.md) · [来源](../runtime/scope-v1.md) · [版本锁](../runtime/lock-v1.md) · [字段](transition-v1.json) · [反例](transition-v1-cases.json)

**局部技能可以边维持动作边咨询。** 接住笔以后，手指需要继续纠正滑动，头部才有时间找到笔。接近落脚时，新计划可能来不及改变支撑脚。需要先确定原闭环还能维持多久，哪些条件允许切换，咨询没有结果时谁负责收尾。

本配置是单个执行资源在同一委托内的可选扩展。A 和 B 是同一个已装载技能内预先批准的两种控制方式，过渡控制器也已装载。目标、控制接口、权限、判据、资源和最终写入方均不变。没有第二个写入点。跨代、换技能、改目标或改写入方仍须走原有交还程序。另一个资源是否可以同时启动由平台联锁和各自的委托决定。

## 先选是否可以等待

- **现有 `ask`** 适用于必须暂停普通写入、可由平台处理等待的情形。接收后清除待提交候选，保持 `waiting / review`，仍按原流程复核、恢复或退出。阻塞式求助使未结束的咨询失效，即使随后又回到 `running` 也不能复用。
- **本配置的咨询** 只在仍能独立维持反馈且有明确恢复边界时发起。局部保留 `running`。执行方在本机冻结一次从 A 到 B 的问题，只允许咨询方回答是否推荐这个 B。答复没有基础 `advise`、`resume` 或写入权限。不能借咨询直接接入另一份控制程序。可由规则或求解器回答。已有 [Forecast 1](../planning/forecast-v1.md) 的运行中答复仍只适用于原 `ask`，不能改贴为本配置的答复。
- **平台保护** 可以随时打断两种流程。没有适用的维持或过渡方案、保护已触发、执行结果未明时，应由平台立即按已核定的处置方案行动并追踪在途后果。保护不等待咨询。任何拒绝、超时、进程退出或停止发包都不证明物理过程已结束。

## 切换的物理含义

用 X 表示当前证据仍允许的状态集合。它应包含执行器和物体状态、接触关系、控制器内部状态、在途命令以及可能影响结论的不确定性。过渡期间的每个时刻 s 都有允许集合 K(s)。B 可接手的状态集合为 D(B)。以下给出一组可检验的充分条件。

1. 对 X 中每个状态及声明范围内的扰动、延迟和执行分支，实施过渡时，在实际接手或转入恢复之前，整个可达集合均包含于相应的 K(s)。
2. 对成功过渡的每个可能接手时刻，届时的可达集合包含于 D(B)。接手前保留旧支撑或落实等效替代。若某些分支可能失败，须能在约定时间内识别并转入已验证的恢复过程。
3. 维持 A 的每一拍也应检查整个间隔，保证到下一次复核以前仍有退路。停等、保持上次指令、继续反馈、无驱动滑行各有不同的动力学。平台必须明确允许哪一种。

不要求使用特定数学工具。任务可引用计算证明、标定后的保守范围、实测判据或仅限指定仿真的经验结果。分别标明假设与证据等级。检查器无法根据一份摘要证明模型真实或覆盖所有扰动。观察到接手条件不足时保留未知，禁止把一次成功轨迹提升为集合证明。

### 本地时间预算

在执行时钟上冻结四个时刻。咨询从 `opened_ns` 开始，`until_ns` 是选择过渡的开区间上界，`limit_ns` 是允许受控过渡或恢复结束的最晚时刻，`deadline_ns` 是原委托截止。后两者不能靠新的答复或读数延长。另声明三个保守的时长上界。

| 字段 | 从当前检查时刻起需要覆盖的内容 |
| --- | --- |
| `review_ns` | 维持到下次本地复核或看门狗响应的最长间隔，包括调度误差 |
| `transfer_ns` | 从选择 B 到完成接手或确认需要中止过渡的最长时长，含处理、队列和物理响应 |
| `recovery_ns` | 从触发恢复到进入约定恢复状态的最长时长。恢复动作的权限与证据独立 |

令剩余时间为 H = limit − now。只有 transfer + recovery ≤ H 才考虑 B。若要继续 A，至少还需 review + recovery ≤ H。恢复余量在整次过渡中保留。比较使用整数差或足够宽的整数，中间结果不得回绕。界限只能用于其声明的接触相位、姿态、反馈与环境。实际条件恶化时立即收紧或关闭咨询，不能用未来状态证明过去的决定。

## 本地检查记录

[transition-v1.json](transition-v1.json) 是封闭字段表，类型沿用 0.2 与 Lock 1。每行记录一次咨询从开始到当前的有序检查序列。`checks` 至少一项。过渡已经写入且有后续复核时，另附非空的 `transfer` 序列。两者均可为任意有限长度。实时实现可只保存固定大小的当前状态，日志另存。此处没有新增基础消息。

- `intent` 冻结版本 `"1"`、实际 Lock 1 绑定摘要 `pin`、运行、资源、时钟、任务、代次、目标、本代唯一的 `consult`、`source / target`、过渡契约摘要 `contract` 和时间预算。契约须给出适用范围、状态和证据要求、允许的 A、过渡与 B、独立保护、失效处置和退出判据。一项资源同一时刻只能有一个生效的咨询。新问题取代原问题时不得刷新既有物理期限。
- 每次检查的 `current` 是接收端此刻仍生效的意图摘要，沿用 Lock 1 的规范字节。绑定、委托、咨询、授权或控制方式失效时清空。接收端同时提供实际的 `phase` 和 `now_ns`。应用负责核对运行与真实装载、`deadline_ns / tick_ns / ttl_ns` 及当前资料。远端不能填写这些本地事实。
- `reply` 为本次新到的答复或空。仅接受一次，空值不清除已收到的答复。答复保留原问题摘要、推荐与否和本地接收时刻。接收前核对渠道与身份，无关报文丢弃并记录。不能把未到达的建议当作已就绪。
- `frame` 是本次最新完整观测及领域复核，或空。使用基础 `observe` 的样本号、采样时刻、误差与 `clear`。测量合成遵循[多源时序](../../base/dimensions.md)。`evidence` 关联原始测量、状态估计、每项判断依据、已执行指令、当前承诺和监测版本。每次独立检查要有新观测。首次可在发问当拍检查。
- `recovery` 表示现在仍有核定的恢复方案。能够继续 A 到下次检查且保留退路由 `maintain` 表示。B 的接管范围、全程过渡条件、解除原支撑与在途责任是否已获保证分别由 `entry / path / release` 表示。这里检查的是当前可采取的方案。仍需在实际过渡时监视是否真的接手。未决命令若尚无可靠处置证明，`release` 不得为 `pass`。涉及其他资源的确认须来自相应权责方。既有全程违规继续受 C4 约束。

### 判定顺序

1. 先检查整条记录的结构、类型、字段集合、版本、枚举和非空序列。错误返回 `invalid_transition`。A 与 B 须不同，opened < until ≤ limit ≤ deadline，0 < tick < ttl，review 和 transfer 均不小于 tick。否则为 `invalid_window`。
2. 按接收顺序处理。在 `checks` 内，只有 `keep` 后可再检查，否则为 `closed_transition`。当前时刻不得早于上次检查，第一次以 opened 为前时刻，违反为 `clock_regression`。非空的 current 不匹配返回 `obsolete_consult`。current 已清空、phase 非 running 或到达委托截止时，得到 `inactive / authority`，不处理答复与观测。
3. 新答复摘要须匹配、尚未收到过且到达时刻位于前时刻到当前时刻的闭区间，否则依次为 `wrong_consult / duplicate_reply / invalid_arrival`。存在观测时要求 opened ≤ L = sampled − error ≤ U = sampled + error ≤ now，否则为 `invalid_timeline`。样本号和标称采样时间分别严格递增，否则为 `sample_order`。
4. 下表自上而下采用首个匹配项。除表中明确允许者，任何 `unknown` 均不能当作通过。空帧只用于标记缺测。

| 条件 | 状态 | 原因 |
| --- | --- | --- |
| 距前时刻大于 review | protect | monitor_gap |
| now + recovery > limit | protect | reserve_lost |
| now ≥ until | protect | expired |
| 收到明确不推荐 | protect | declined |
| 无观测 | protect | missing |
| now + tick ≥ L + ttl | protect | stale |
| clear 为假 | protect | blocked |
| recovery 判断未通过 | protect | no_recovery |
| now + transfer + recovery > limit 或 now + transfer ≥ deadline | protect | transfer_late |
| 推荐已到，L 严格晚于到达，entry、path、release 全通过 | offer | null |
| maintain 未通过 | protect | cannot_maintain |
| now + review > until，或 now + review + recovery > limit，或 now + review ≥ deadline | protect | last_review |
| 其余按第一项缺口，依次为尚无答复、缺少答复后观测、入口、过渡、解除约束 | keep | pending / reobserve / entry / path / release |

### 写入后怎样确认接手

`offer` 结束咨询阶段。只有首个过渡候选在同一执行点成功提交，才能进入过渡阶段。此时冻结接手截止时刻 F = 首次实际提交时刻 + transfer。即使后续检查全数通过，也不能延长 F。咨询窗口 until 到期不影响已按时开始的过渡。

每项 `transfer` 由前一拍成功写入的投影 `write` 和本次 `check` 组成，仍在原意图下。检查器按以下顺序处理。

1. 终态后再检查返回 `closed_transition`。首项须接在 `offer` 后，后续项须接在 `advance` 后。投影的序号为正且在过渡内严格增加，起点等于前一次检查时刻，终点等于起点加 tick。任一不符返回 `invalid_dispatch`。接收方须核对同一绑定、任务、代次、实际写入及完整记录。序号与前期普通写入的顺序仍由基础 C3 核对。
2. 沿用上述时序、失效、答复与观测检查。已接受的答复不能重复。样本顺序跨阶段连续。沿用 `monitor_gap` 和 `reserve_lost` 检查。若 now > F，转入 `protect / transfer_timeout`。继续沿用 `missing`、`stale`、`blocked` 和 `no_recovery` 检查。
3. 若 now 早于前一拍结束时刻，转入 `protect / in_flight`。过渡中的 `path` 覆盖已走过的过程和剩余路线，未通过则为 `protect / path_lost`。此时 `entry` 要求**实测已在 B 的接手范围内**，`release` 要求本次解除旧支撑和在途责任的条件已落实。两者均通过且 L 不早于前一拍结束时刻，返回 `admit / observed`。这一拍的接手确认本身不写入。原技能可在相同授权范围内开始 B 的普通候选。
4. 否则检查 `maintain` 是否足以维持**过渡控制器**至下次复核，未通过为 `protect / cannot_maintain`。若 now + review > F 则为 `protect / transfer_timeout`。其余返回 `advance`，只考虑继续过渡一拍。依次选首项缺口，L 早于前次写入结束为 `await_effect`，未确认进入接手范围为 `await_entry`，未能解除责任为 `await_release`。

每行回复 `error` 和 `decisions`。错误时前者为错误码，后者为 `null`。无错时前者为 `null`，后者依次对应 `checks` 和 `transfer` 内的各次检查，逐项给出 `state` 和 `reason`。最后一项为 keep、offer 或 advance 时只有前缀。未记录时段的后果未知。离线记录无效不抹去已经发生的物理写入。

## 如何作用于执行

- `keep` 只允许考虑继续 A 的下一拍。不能把它用作放行 B 的证据。`offer` 消费本次咨询，只允许考虑本次过渡的首个候选。它不代表 B 已实际接手，也不证明 A 可以立刻撤掉支撑。
- 在最终可阻止旧指令生效的位置，以真实提交时刻和本次候选对应的最新观测检查。预计算结果不保留资格。执行者必须串行核对候选所属方式、序号、时效与结论，再经原 `propose / commit`。提交前任一事实改变须重新计算或放弃。被拒、是否写入不明、过渡未按时完成时不得沿用这次 offer。
- `protect` 结束咨询，转入独立平台处置，阻断旧普通候选。`reserve_lost / monitor_gap / no_recovery` 等情况下可能已经失去保证，不得把调用保护等同于恢复成功。`inactive` 让位给已有屏障或接收方的撤销处置。格式或历史错误也不提供任何动作资格。
- 本地计时器须在无消息时独立检查。终止、失效、消费、故障和恢复均须持久记录。另追踪首次实际提交、在途结束、B 接手实测、验收、未解除责任和退出。只有领域确认接手，才从过渡转入通常的 B 控制。过渡若需多拍，每拍仍走原执行检查。中止或接手时不得遗留仍可提交的旧候选。无可用监测和处置能力时不得接入本配置。
- 分开记录任务结果、恢复是否达标及退出是否获证。例如撤销后物体仍在漂移，超出恢复时限可以判恢复未通过，任务在没有独立违规证据时仍为未知。若已证实越过任务的全程边界，后续停稳也不能抹去违规。重新委托仍受基础退出屏障约束。

在 `TR-86` 里，A 在时刻 20 和 28 继续反馈。时刻 32 的观测允许尝试切换。第一拍过渡到 34 结束，仍缺少进入 B 接手范围的证明。继续过渡一拍到 36，时刻 38 收到完整证据才确认接手。若只保留前三次检查且缺少后续写入记录，则仅能知道当时允许尝试过渡。数字使用合成时钟上的纳秒。

```sh
python3 -B conformance.py --transition --case TR-01 --emit
python3 -B conformance.py --transition --case TR-86 --expect
python3 -B conformance.py --transition -- ./my-transition-checker
```

## 理论来源

控制器的目标集合与后继入口的关系可参考 [Burridge、Rizzi 与 Koditschek，1999，§3.1](https://kodlab.seas.upenn.edu/uploads/Kod/Sequential1999.pdf#page=18)。有界扰动下沿轨迹检查状态范围可参考 [Majumdar 与 Tedrake 的反馈运动规划](https://arxiv.org/abs/1601.04037)。监测间隔及恢复控制器需要足够响应时间的前提可参考 [Slagel 等，2024](https://ntrs.nasa.gov/citations/20240007986)。本配置的时序规则和复核记录是织翎的工程选择，不继承上述工作的稳定或安全保证。
