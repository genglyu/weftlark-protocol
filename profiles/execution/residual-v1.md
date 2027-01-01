# 动作预测与实测核对 Residual 1

[基础协议](../../SPEC.md) · [推演](../planning/forecast-v1.md) · [按需观测](sampling-v1.md) · [字段](residual-v1.json) · [案例](residual-v1-cases.json)

**动作前登记预期，执行后用可比观测核对。** 任务通过、预测符合和允许下次复用是三个独立判断。目标恰好移到末端附近时，任务可以成功，先前对末端运动方向的预测仍可被推翻。反过来，即使预测准确，任务也可能失败。

这是依赖 [Scope 1](../runtime/scope-v1.md) 与 [Lock 1](../runtime/lock-v1.md) 的可选旁路记录。一份预测对应一次整组写入和其后的一个测量窗口。预测可来自 [Forecast 1](../planning/forecast-v1.md) 的已选分支、解析几何、神经网络、固定程序或人。只要事前能给出可测量的区间，就可以在没有高层求解器的设备上核对。不能直接比较的位姿、周期角、分类标签或相关误差需由领域实现先定义可比较量和保守误差界。

若要判断是否仍应选择这条路，另见[承诺兑现与排序复核](../planning/abstraction-v1.md#承诺兑现与排序复核)。所选动作按预计完成时，替代方案仍可能已经改善。

## 证据与时钟

1. 提议方保存 `prediction`。`pin` 绑定本次运行、机体和资源。`task / generation / seq` 对应一次具体候选。`model` 指向本次模型、使用的参数、特征提取、误差界和适用条件，`basis` 指向动作前可见的观测和上下文，`action` 是按声明顺序、以已绑定单位表示的**整组控制值整数数组**的 Lock 1 规范摘要。`stream / clock / calibration` 确定比较用的观测源、时间基准和标定。事后拟合只能另记为复盘。
2. 在真正允许写入前，受信宿主将预测冻结，保存摘要和先后顺序。`issued_ns` 与计划写入 `at_ns` 可以位于同一拍。时刻相等时仍须有先登记后写入的记录。最终写入方独立检查授权，并用实际下发值重算 `write.action`。只有已提交的动作才能形成 `write`，附登记时的 `prediction` 摘要、真实起止时刻和可空回执时间。候选被替换或限幅后，原预测不能用于不同的动作。回执只确认本次交付，关节卡住也可能有回执。
3. 观测方给出 `frame`。`after_seq` 来自覆盖采样区间的写入履历，要求其间最后一次普通写入就是被核对的这一次。序号不明、区间跨越另一次动作、平台保护改变了运动或场景失去可比性时，宿主应停止当前比较。`evidence` 指向来源独立的测量记录，包含原始采样身份。像素恰好相同的两次测量可以不同，重复读取同一帧不能当作新证据。`ready_ns` 包括传输和测量处理。`quality` 为 `pass` 时提交测量区间，其他情况 `bands=null`。
4. 执行侧按运行和预测摘要分别保管 `current`，用本地 `now_ns` 核对。先到观测尚无回执时可暂存至截止。只有 `pending` 可以继续等待。最终判定、撤销、换代或替换时原子消费或撤去该项。多个假设可分别登记并引用同一次实际动作。检查器不提供持久存储、通道认证、动作分配或证据独立性的证明。宿主须逐一核实这些事实。

## 数值比较

使用任意有限非空的有序通道表。预测和实测逐项对应同名同单位，区间为含端点的整数上下界。实测量化、标定和提取误差纳入测量区间，不能把未知当作精确零。阈值和窗口在动作前冻结。若需要跨时刻比较，分别登记预测并明确中间全部动作的可比性。这个最小配置只认可单次写入。

- 任一通道的两区间完全分离，结果为 `contradicted`。它推翻的是这次带条件的具体预测，原因可能包括模型、传感器、初态、扰动或执行问题。
- 每个实测区间都完全落在对应预测内，结果为 `consistent`。过宽的预测也可能成立，训练和选用时还应报告区间宽度、覆盖率和代价。
- 其他情况为 `inconclusive / overlap`。只在边界接触也可能仍有歧义。点测量恰落在预测端点则包含在内。

这些结论不自动触发任何操作。局部控制器可以按预定规则重观测、发起 `ask`、在仍能维持控制时[咨询](transition-v1.md)或退出。收到建议后仍须重新观测、复核和提交。适用范围、模型和技能的长期变更另走[学习记录](../learning/learning-v1.md)。比较结果不能替代 `verify`，没有反例也不能自动晋级。

## 一致性检查

每行一个 JSON 对象。沿用 [wire.json](../../base/wire.json) 的类型和 [Lock 1](../runtime/lock-v1.md) 的摘要规则。检查器按以下顺序返回首个错误，拒绝时 `state / reason` 均为空。只接受[字段表](residual-v1.json)列出的完整字段。

1. 结构、重复字段、类型、标识、版本、枚举、摘要、质量与区间有无不符为 `invalid_residual`。通道表为空、名称重复或下界大于上界为 `invalid_bands`。
2. `current` 为空或与规范化 `prediction` 摘要不符为 `obsolete_prediction`。须有 `issued_ns ≤ at_ns < ends_ns ≤ from_ns ≤ through_ns < until_ns` 且 `now_ns ≥ issued_ns`，否则 `invalid_window`。
3. 有 `write` 时预测摘要、绑定、任务、代次、序号、动作摘要、起止时刻必须对应，否则 `wrong_write`。有 `frame` 却无写入，或运行绑定、任务、代次、最后写入序号、观测流、时钟、标定不符为 `wrong_frame`。可用测量的通道数、名称、顺序或单位不符为 `wrong_channels`。
4. 已登记的实际写入应在当前时刻或更早。非空回执应在写入与当前时刻之间。测量时刻误差区间为 `[L,U] = sampled_ns ± error_ns`，要求 `0 ≤ L ≤ U ≤ ready_ns ≤ now_ns`。违反以上时序为 `invalid_timeline`。所有时间比较在执行时钟上进行，计算不能回绕。
5. 缺写入、缺回执、缺观测依次取首项原因 `no_write / unconfirmed / missing`。`now_ns < until_ns` 时为 `pending`，否则为 `inconclusive`。无写入证据无法证明设备未动。记录齐全但达到或超过截止时为 `inconclusive / late`。
6. 有效记录的 `[L,U]` 未完全包含在 `[from_ns,through_ns]` 内为 `inconclusive / timing`，质量未通过为 `inconclusive / quality`。再做数值比较。`consistent / contradicted` 的 `reason` 为空。非拒绝结果 `error` 为空。

```sh
python3 -B conformance.py --residual --case RSD-01 --emit
python3 -B conformance.py --residual -- ./my-checker
```
