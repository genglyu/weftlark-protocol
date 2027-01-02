# 织翎 0.2 的数学语义与可机检性质

[行为规范](SPEC.md) · [控制权模型](formal/Control.lean) · [验收模型](formal/Evidence.lean) · [证明检查器](formal/check.py)

**要回答的问题**　如果上层迟到、候选重复投递、证据恰好与撤销同刻，局部程序还能写吗？一次成功能否追溯到合格的证据？本页给出单资源基础协议的数学表达。Lean 证明覆盖下表列明的性质。报文字段、拒绝码和处理顺序仍由 [SPEC](SPEC.md) 决定。任何语言的适配器均可使用原有回放接口。

## 先看一个只有顺序不同的例子

同一代最后一笔动作在 4 ns 结束。假定时间映射可信，证据新鲜，所有评分都通过，以下事件的处理时刻都为 4 ns。

| 交付顺序 | 验收时可用的事实 | 结果 |
| --- | --- | --- |
| `effect(1) → finish → verify(1)` | 屏障形成时已经见过证据 1 | `early_proof`，仍为未知 |
| `finish → effect(1) → verify(1)` | 屏障后首次收到证据 1，采样下界也为 4 ns | 可成功，即使退出条件仍未成立 |
| `finish → ack(0) → verify(1)` | 只有收尾回执 | `missing_proof`，仍为未知 |

前两行的区别无法由时间戳单独表达。对照 [Evidence.lean 的可判定例子](formal/Evidence.lean) 和基础轨迹 `T-31`、`T-33`、`C4-01`。表中时刻仅用于推理。

## 1　系统边界与事件

固定一个冲突资源 $r$，所有普通写入路径在同一执行端串行化。设输入为 $e_i$，处理完前 $i$ 个输入的状态为 $s_i$。每行回放产生唯一答复 $o_i$。

$$
(s_i,o_i)=\delta_r(s_{i-1},e_i),\qquad i=1,2,\ldots
$$

同一执行端按交付序号 $i$ 排序。可信处理时刻 $t_i$ 以整数纳秒表示，可以相等。版本、结构、配置、资源或时间回退检查拒绝的输入不推进时钟。通过这些检查后，先推进时间并处理到期，再检查角色、键和操作。旧代消息可以让当前代到期，却不能取得当前代写权。拒绝输入不总是状态自环。

把完整运行投影到两个互补的问题。控制权投影跨越多代，验收投影在换代时重新开始。同一行可能产生零个或多个投影步骤，例如先到期再拒绝。模型忽略的检查仍须由适配器执行。

| 投影 | 保留的量 | 作为前提或省略的部分 |
| --- | --- | --- |
| [Control](formal/Control.lean) | 已受理的最高代次、阶段、已提最高序号、唯一待提交窗口、上次写入结束时刻 | 同一任务与资源、角色绑定、轴和观测内容、求助细节、退出证明等由外层检查。允许提前清空候选或交还，扩大可研究的路径集合 |
| [Evidence](formal/Evidence.lean) | 本代最后写入结束时刻、最新效果证据、屏障时刻和当时已见的证明号、原始结束原因是否为正常完成、结论 | 已接受的提交、屏障、违规与退出事实，原时钟与环境、目标、判据、来源、证据编号与重复验收检查。模型另行核对最终证据与评分 |

时刻、代次和序号在证明中取自然数，协议线上范围见 [第 2 至 3 节](SPEC.md)。实现拒绝越界，计数器用尽后不回绕。轨迹长度不设上界。这里没有假定任意两台主机自动互斥，也没有把传感器声明当成物理真值。

## 2　控制权、求助与最终写入

一次授权的键为 $k=(r,\mathrm{task},g)$，新代次满足 $g' \gt \max(g,\mathrm{floor})$。控制状态取

$$
G=(g,\phi,q,p,H).
$$

首次授权前，模型中的 $g$ 取配置下界，此时线上的 `generation` 仍为 0。阶段记为 $\phi$，本代已接受的最大候选序号记为 $q$。候选窗口 $p$ 为空或与 $q$ 唯一绑定。最近一次成功写入的结束时刻记为 $H$，初值为 0。

- 只有 `idle` 或 `closed` 可接受新一代。此时重置 $q=0$ 和 $p=\varnothing$。
- 运行中收到新观测或接受 `ask` 时清空 $p$。`waiting` 收到建议进入 `review`。`resume` 需要新观测，恢复后仍须另提候选。等待或复核超时进入 `retiring`，这依赖宿主在静默时驱动时钟。
- 新候选只在 `running` 下以 $q' \gt q$ 替换。成功写入消费候选并更新 $H$。重叠导致的拒绝可以保留候选，不能把一次拒绝计为一次写入。
- 撤销、否决、到期、正常结束等退出屏障清空候选。`exit` 只能让资源进入 `closed`。解除否决也无法恢复原代。

`Control` 把 $H$ 当作跨代保留的辅助量。实际实现可以在换代时重置本代计时，因为合格退出要求 $H\le L_{\rm exit}\le t_{\rm exit}$，此后同资源时钟单调。若重启后没有这一连续性，须先按 [C1](SPEC.md) 重新建立可接管条件。

### 计算一次提交能否覆盖整拍

令观测标称时刻为 $m$、误差界为 $\epsilon$，真实采样时刻 $\tau\in[L,U]=[m-\epsilon,m+\epsilon]$。受理时刻为 $a$，到达时刻为 $t_o$。必须先有 $a\le L\le U\le t_o$。求助后恢复还要求 $L \gt t_{\rm advice}$。

令周期为 $\Delta$、候选截止为 $X$、委托截止为 $D$、观测寿命为 $T$。窗口 $w=(\Delta,X,D,L,T)$ 在检查时刻 $t$ 的必要条件为

$$
\operatorname{Usable}(w,t)\iff
0<\Delta\ \land\ t+\Delta<X\le D\ \land\ t+\Delta<L+T.
$$

提议和最终提交都代入各自的 $t$。最终提交另需 $H\le t$，当前键、序号、写入角色和观测仍匹配、`clear` 成立。对任意数量的轴 $j$，目标还要满足

$$
\ell_j\le v_j\le u_j,\qquad |v_j-v^{\rm last}_j|\le d_j .
$$

这里 $v^{\rm last}$ 是上一次实际提交值，每轴步幅限值为 $d_j$。轴约束由实现检查，未纳入此处的 Lean 投影。若 $\Delta=2, X=12, D=15, L=0, T=10$，在 7 提议可行，在 8 提交恰好碰到观测寿命边界，必须拒绝。

### 任意两次写入的约束

写入记录 $A=(g_A,q_A,b_A,f_A)$ 占用半开区间 $[b_A,f_A)$。记 $\to^*$ 为任意有限步，包括零步。对同一资源，

$$
s\xrightarrow{A}t\to^*u\xrightarrow{B}v
\ \Longrightarrow
f_A\le b_B\ \land
\big(g_A<g_B\ \lor\ (g_A=g_B\land q_A<q_B)\big).
$$

证明保留一个归纳不变量。过去的写入要么属于更早的一代，要么在本代的序号严格更小，要么与当前序号相等且此时没有候选。每一步还保持 $f_A\le H$。这同时排除重复写和区间重叠，允许下一代从序号 1 开始。

## 3　验收、退出与历史违规

在同一代中，设最新效果证明号为 $p_e$，最新退出屏障的时刻为 $B$，处理屏障时已经见过的最大证明号为 $c$，本代最后一次写入的结束时刻为 $F$。当前代未写时 $F=0$。效果证明号从正数开始且严格递增。核验请求引用 $p$，最新效果的采样下界为 $L_e$。

$$
\operatorname{Final}(p,t)\iff p=p_e\ \land\ c<p
\land\ \max(B,F)\le L_e\le t\ \land\ t<L_e+T.
$$

每次退出中的新屏障都更新 $(B,c)$，保留首次退出原因。`verify` 和 `exit` 共用这个时间与顺序判据。`exit` 另需仍在退出中并有 `exited=true`。验收要求正常结束且本代已有写入，即 $F \gt 0$。原连接与环境、目标、判据和独立来源也须核实。

令评分向量 $z=(\mathrm{target},\mathrm{constraints},\mathrm{history})$。对尚未确定的结论，符合条件的验收给出

$$
A(z)=
\begin{cases}
\mathrm{failure} & \exists j,\ z_j=\mathrm{fail}\\
\mathrm{success} & \forall j,\ z_j=\mathrm{pass}\\
\mathrm{unknown} & \text{其他情况}.
\end{cases}
$$

一项已核实的 `violation` 在该代覆盖成功，失败维持到该代结束。任务结论和动作权限分别演进。例如 `running / failure` 可以继续持有写权。若危险条件要求立即阻断，平台需另行否决并按其约束处置。证明中 `ack` 和 `exit` 不修改任务结论。新一代不能借用本代的成功或退出证明。

### 可选的逐件目标判定

[Completion 1](profiles/execution/completion-v1.md) 在进入 `verify` 之前计算目标项。设 $I$ 为冻结的逐件评分列表，每个应验对象恰有一项，缺证补为未知。$C$ 表示点名清单成立或范围覆盖已证实，$E$ 表示工单允许空集。结构错误不进入本投影。对任意有限列表，目标项满足

$$
\begin{aligned}
g=\mathrm{pass} &\iff C\land(I\ne []\lor E)\land(\forall x\in I,\ x=\mathrm{pass}),\\
g=\mathrm{fail} &\iff \mathrm{fail}\in I\lor(C\land I=[]\land\neg E).
\end{aligned}
$$

其他结果为未知。上述公式不读取候选数。证明假定投影如实保留清单及每项证据，无法证明传感器覆盖、来源独立或代码确实按投影生成了目标项。

### 看见相同的历史，实际结果相反

在[交叉复核](profiles/learning/cross-review-v1.md)中，设初态和扰动为 $s$，完整可见历史为 $H(s)$。取一个真成功 $s_+$ 和一个真失败 $s_-$。确定性三值验收程序 $V$ 还要同时满足该对起点上不误放、不误拒，则

$$
H(s_+)=H(s_-)\quad\Longrightarrow\quad V(H(s_+))=V(H(s_-))=\mathrm{unknown}.
$$

这是对单个等价类的限制。历史包括程序能读到的时钟、记忆和参数，若使用随机数则固定同一随机流。位置相近或最后一帧相同不足以应用这一定理。是否真的存在这对轨迹要由领域记录另外证实。

### 改成主动观察能否打破相同的历史

设 $o(x)$ 是一次完整可读输入，$F(x,a)$ 是给定动作后的状态。时间、丢帧及预先固定的扰动流都可放进状态。若某个关系 $R$ 满足

$$
xRy \Longrightarrow o(x)=o(y)\quad\land\quad
\forall a,\ F(x,a)\,R\,F(y,a),
$$

则从相同记忆出发，任何根据已见历史选择下一步的确定性程序，在这对状态上生成的任意有限长度观测历史都相同。证明按步数归纳。同一历史产生同一动作，关系对该动作封闭，下一拍仍读到同样的值。若两边最终成败仍相反，上一条定理也适用。

这里有两个不同的问题。感知能否区分状态，控制能否在无需区分的情况下让两边都成功？若两边都失败，验收也可能变得容易。见[主动观察的分项复核](examples/learning/active-observation.md)。一条同读数轨迹无法证明所有动作都保持关系。更换读出函数、引入参照、延长有效观测时段后需要重新检查前提。

### 新证据在什么条件下能消除未知

[多拍补证](profiles/execution/evidence-window-v1.md)固定同一条轨迹、同一命题。令 $S_0$ 覆盖原历史的相容解释。第 $i$ 个有效读数允许的解释集合为 $C_i$。缺测不增加约束。要对同一个解释同时检查所有条件。

$$
S = S_0 \cap \bigcap_i C_i,\qquad
V(S)=g \iff S\ne\varnothing \land (\forall s\in S,\ T(s)=g),
\quad g\in\{\mathrm{pass},\mathrm{fail}\}.
$$

其余返回未知。空集另报冲突。若真实解释仍在集合中，确定结论必与它一致。非空收窄保留原有确定结论。若新读数错用了相位或误差界，即使还剩解释，真实一项也可能被误删。此时确定答复仍可能出错。

Lean 对剩余解释的三值列表证明充要条件和非空子集性质。它不证明领域模型覆盖真实状态，也不证明读头精度、输入筛选、执行时限或旧程序遵守上述判据。

### 一条经验最多能推迟多少次复查

[Reconsideration 1](profiles/planning/reconsideration-v1.md) 只将核实后的本机无进展记录投影为 `localFlat`，补充 $K$ 次推迟机会。在相邻两次这样的记录之间，令 $b$ 为期初余额，$d$ 为发出的 `defer` 答复数（即使随后仍做了检查）。可选且有余额时用去一次，受保护或失效时清零，同伴建议、预算不足等不增加余额。这一段始终有 $d \le b$。第一份本地证据前取 $b=0$。因此有 $m$ 份合格记录的单个实例最多建议推迟 $mK$ 次。

Lean 证明的是每段的上界。宿主负责将时间、身份和原始记录正确投影，并保证机会被呈报。如果宿主根本不再调度某方法，这个上界仍成立，却不能发现任何变化。

## 4　证明清单

| Lean 定理 | 可据此推断的性质 |
| --- | --- |
| `Control.pending_only_running` | 从无候选状态出发，任意可达状态若有待提交候选，则仍处于运行阶段 |
| `Control.proposal_origin` | 从空候选出发，后来出现的窗口必在某个提议时刻满足过窗口条件。提交时还要复核 |
| `Control.ordered_writes` | 同一资源任意两笔写入有序且不重叠，三元组 $(r,g,q)$ 不能重复写 |
| `Control.no_return` | 进入退出阶段后，无论中间经历多少步，后续写入的代次都严格更大 |
| `Control.entire_tick` | 写入具有正时长，整拍严格早于截止，对所有 $\tau\ge L$ 都早于 $\tau+T$ |
| `Evidence.success_origin` | 从非成功状态到成功的历史中，必有一次三项全通过的验收。该步之前已有写入、正常结束、最新且在屏障后取得的有效证明 |
| `Evidence.failure_sticks` | 在本代任意位置加入一项已确认违规，其后任意多步的结论都为失败 |
| `Evidence.need_new_effect` | 屏障后没有新效果记录时，任意多条后续事实都不能让旧证明通过最终检查 |
| `Evidence.completion_pass`、`Evidence.completion_failure` | 对可选 Completion 1 的逐件评分列表，目标通过和失败分别满足上面的充要条件 |
| `Evidence.consensus_exact`、`Evidence.refinement` | 多拍补证只有非空且意见一致才有确定结论，非空收窄保留确定结论 |
| `Evidence.bounded_deferral` | 没有新本地依据时，任意长的建议与复查序列都不能超支期初余额 |
| `Evidence.feedback_equivalence` | 在上述关系下，因果反馈不能打破观测历史的相等性 |
| `Evidence.indistinguishable` | 固定验收程序面对可见输入相同的成败对，若两类错误都不犯，只能同时报未知 |

这些是两个投影各自的定理。完整报文到投影的转换、两个投影间的同步、具体实现对模型的精化仍需另证。定理约束允许发生的行为，未证明任务一定完成、求助必有响应、闭环稳定、真实设备及时制动或学习出的策略可靠。

## 5　怎样复核

从协议仓根目录运行，使用 [Lean 4.24.0](https://github.com/leanprover/lean4/releases/tag/v4.24.0) 和随附的 Std。`formal/lean-toolchain` 供 elan 选择工具链。普通协议回放仍只需 Python。

```sh
python3 -B formal/check.py
python3 -B formal/mutations.py
python3 -B reference.py --case T-31
python3 -B conformance.py --lint
```

检查器要求指定的定理均给出 `#print axioms` 报告，警告视为错误，只允许 `propext`、`Classical.choice` 和 `Quot.sound`。详见 [Lean 的证明核验说明](https://lean-lang.org/doc/reference/latest/ValidatingProofs/)。

[变异检查](formal/mutations.py)先核对原版，再在临时副本中逐次改坏一条规则。每份改动后的模型定义必须单独通过编译，连上原定理和例子后必须出现错误。例如允许旧代重新授权、把有效期改为含等号、让回执直接产生成功。这个检查有助于发现定理与实现共用错误条件的情况。证明脚本失败本身不等于已经构造出反例。

改动控制权或证据规则时，同时检查对应公式、模型、正反例和真实适配器。若模型与规范出现差异，先记录最短分歧，不应据此扩大任何实现的权限。
