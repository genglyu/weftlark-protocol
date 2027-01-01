# 用规则组合基本动作 · Routine 1

[程序化技能](../../guides/programs.md) · [信息流](../../guides/flow.md) · [基本委托](../../SPEC.md) · [样例](routine-example.json)

这是 0.2 的**可选局部程序示例**。可以用其他表示实现相同的技能端口。选用此例的实现可以对读一份规则表与一条有序记录。没有新增基本报文、写入方或审批途径。

## 分工

编程智能体可以分析轨迹、编写基本动作、拟合参数和安排条件分支。运行端冻结其中一版，只读本地整数信号和有序事件。一次调用产生一拍候选。只有外部提供的同笔写入记录和独立效果判定才能让规则继续。需要连续多拍的动作可重复调用，每次复核。紧急保护、持续控制与接管时限由平台独立承担。

当局部程序的前提失效，保留其失败与退出证据。若要从改变后的现场重排一次尝试，可由任务层使用 [Recovery 1](../../profiles/execution/recovery-v1.md)。下一次尝试可以复用同一动作程序，但须重新核实对象、参数、资源和委托。

## 对读格式

一行一个 JSON 对象 `{program,pin,run,events}`。下文列出的键恰好出现一次，顺序任意。拒绝重复键、非整数数值、越界值、未知枚举和多余字段。`-0` 读成整数零。所有名称符合 `[A-Za-z0-9_.-]+`，区分大小写。所有 `*_ns` 是十进制字符串，范围 0 至 2⁶³−1，除 `"0"` 外没有前导零。计数为 1 至 2³²−1 的 JSON 整数。数值为有符号 32 位 JSON 整数。摘要为 64 位小写十六进制串。`H(x)` 沿用 [Lock](../../profiles/runtime/lock-v1.md) 对受限 JSON 递归按键名升序、无空白的 SHA-256 算法。这里的字符串全为 ASCII。

- `pin` 为预期的 `H(program)`。`run` 是 `{id,resource,task,writer,generation,starts_ns,deadline_ns,initial}`。前四项是名称，`id` 在本次接入中唯一，`writer` 标明指令写入的来源根。`generation` 为计数，开始早于截止。`initial` 为装载时最后已确认的指令数值向量。`events` 是按交付次序排列的数组，可为空。
- `program` 是 `{v,inputs,axes,actions,nodes,limit,tick_ns,ttl_ns,wait_ns}`。`v` 固定为 `"routine.1"`。输入与轴分别是有序的 `{name,unit}` 数组，各自内部名称唯一，两项均用名称语法。轴数至少为一。两组维数独立。`limit` 为调用次数上限，按计数编码。`0 < tick_ns < ttl_ns` 且 `tick_ns < wait_ns`。
- `actions` 是非空的 `{name,criterion,target,step,execution,outcome}` 数组，动作名唯一，验收项 `criterion` 也是名称。`target` 与 `step` 为数值向量，步长非负，0 表示维持前次指令。每轴用足够宽的整数算 `previous + clamp(target − previous, −step, step)`。所有指令向量和参数向量严格按轴表排列，长度相同。动作可以被多个节点复用。
- `execution` 问执行器是否实际执行，`outcome` 问局部目标是否达到。两组分别是非空的 `{source,unit,min,max}` 数组。每一组用不同传感通道检验同一个命题。`source` 和 `unit` 为名称，`min ≤ max` 是数值闭区间。一个动作内两组合计的原始来源根 `source` 均须互异且与 `writer` 不同。来源别名、共用依赖和物体归属要在适配时核实。
- `nodes` 是非空数组，首项为入口。每项有唯一的节点名 `name`。`if` 的两条边均须指向表中更靠后的节点。`call` 的边可以指向任意已有节点，包括自身。所有引用都按名称解析，包括未走到的边。唯一性只在各自表内要求。

| 节点的完整字段 | 语义 |
| --- | --- |
| `{name,op:"if",input,at_least,yes,no}` | 指定输入值大于或等于整数阈值时走 `yes`，否则走 `no` |
| `{name,op:"call",action,pass,fail}` | 选择具名动作，效果通过走 `pass`，有明确失败证据走 `fail` |
| `{name,op:"ask"}` | 停止本轮组合，请求上层复核 |
| `{name,op:"finish"}` | 停止本轮组合，申请进入结束复核 |

事件都是闭合对象。每个 `at_ns` 表示本地收到事件的时刻。本例采用同一时钟、零时差。时间区间取左闭右开。

| 事件的完整字段 | 含义 |
| --- | --- |
| `{op:"sense",at_ns,sampled_ns,sample,clear,values}` | 一帧原始输入，`sample` 是计数，`clear` 为布尔值，数值向量按输入表排列 |
| `{op:"written",at_ns,ticket,values}` | 唯一写入方报告已接纳的一拍，示例中起点就是 `at_ns`。`ticket` 是候选摘要，数值向量为实写指令 |
| `{op:"effect",at_ns,write,criterion,readings}` | 针对 `write` 摘要和具名验收项，交付现场读数。按 `execution` 再 `outcome` 的顺序排列，缺测位置填 `null`。非空项为 `{source,unit,sampled_ns,value,proof}`，含来源名、单位名、采样时刻、数值和原始采集摘要 |
| `{op:"tick",at_ns}` 或 `{op:"stop",at_ns}` | 轮询沉默或外部叫停 |

格式错误回 `{"error":"invalid_routine"}`，完整检查包括终止后的事件。格式正确但程序摘要不符回 `{"error":"wrong_program"}`。否则回 `{state,log}`，每个事件对应一项日志，`state` 取最后状态，区分 `ready`、`proposed`、`written`、`ask`、`finish`。后两者只结束局部程序。

## 确定性回读顺序

初始 `ready`，指向入口，已用次数与上个采样编号为 0，`previous = initial`，上个时刻与本段起点均为 `starts_ns`。初始链 `chain = H({program:pin,run})`。每个事件 `e` 先令 `chain = H({prior:chain,event:e})`，不包含输出。`log` 按下列顺序取第一项适用规则。任何求助都进入 `ask` 并记 `{op:"ask",reason}`，任何结束都进入 `finish` 并记 `{op:"finish"}`。

1. 已经终止的后续记录只记 `{op:"ignored"}`。活跃时若 `at_ns` 小于上个时刻，求助 `clock`。否则更新时间。`stop` 求助 `stopped`。到达或超过总截止，求助 `deadline`。在 `ready` 或 `written`，到达或超过本段起点加 `wait_ns`，求助 `timeout`。在 `proposed`，若此刻再写一拍的末端已达或超过提议截止，求助 `window`。用数学整数比较时间，不得回绕。
2. `tick` 只记 `{op:"idle"}`，不延长时限。三个活跃状态只分别接收 `sense`、`written`、`effect`，次序不符求助 `order`。
3. `ready` 时要求 `sample` 严格递增，`本段起点 ≤ sampled_ns ≤ at_ns < sampled_ns + ttl_ns`，否则求助 `sample`。`clear` 为假则求助 `blocked`。首次入口也要等到收到 `sense` 才解释。从当前节点用同一帧走完条件分支。到 `ask` 求助 `rule`，到 `finish` 则结束。到 `call` 时若已用完次数，求助 `limit`。计算 `expires_ns = min(deadline_ns, 本段起点 + wait_ns, sampled_ns + ttl_ns)`。若 `at_ns + tick_ns ≥ expires_ns`，求助 `window`。否则次数加一，保存样本号和这次提议，进入 `proposed`，记 `{op:"call",path,action,seq,ticket,values,expires_ns}`。`path` 为本帧走过的节点名数组，含调用节点，`action` 为动作名，`seq` 为累计调用次数，`ticket` 为本帧更新后的 `chain`，`values` 取动作计算结果。
4. `proposed` 时 `ticket` 和指令逐项匹配才接受，否则求助 `mismatch`。令 `previous` 为该指令，进入 `written`，本段起点为 `at_ns + tick_ns`，记 `{op:"wait",write:H(e)}`。只收到设备回执不能产生效果判定。
5. `written` 时核对 `write` 与上步摘要相同，`criterion` 为本次调用的验收项，读数数组长度与两组合计相同。逐个非空项核对来源与单位符合位置，`proof` 在本次运行所有已收读数中唯一，含同一事件内的其他项。任一不符求助 `mismatch`。再逐个非空项要求 `本段起点 ≤ sampled_ns ≤ at_ns < sampled_ns + ttl_ns`，否则求助 `sample`。
6. 两组各自复算。组内有读数落入范围且有读数落在范围外为 `conflict`，其次有缺测为 `unknown`，其余全在范围内为 `pass`，全在范围外为 `fail`。只有走到这一步的日志额外写 `execution` 和 `outcome` 两个判定。任一组 `conflict` 求助 `conflict`。其次，`execution` 为 `fail` 求助 `unexecuted`。再其次，任一组 `unknown` 求助 `unknown`。余下依 `outcome` 走调用节点对应的边。直接到 `ask` 求助 `rule`，直接到 `finish` 则结束。其余进入 `ready`，本段起点为本次 `at_ns`，记 `{op:"next",node}`，其中 `node` 为新节点名。下一次选择须有新帧。

## 读样例

[夹持与抬升](routine-example.json)有三个决策输入、两个指令轴、两种可复用动作。一次 `pinch` 让闭合设定值向 40 mrad 前进至多 10 mrad，保持升降轴。`finger.encoder` 测本拍相对起点的闭合增量，`gap.camera` 测夹爪间距缩短量。第二次读到 10 mrad，表示又动了 10 mrad。若已经接近饱和，剩余行程太小，增量检查可以失败。两次都通过只证明夹爪按预期前进。

第三帧力值为 52 mN，规则选择 `lift`，保持闭合指令并把升降目标设为 25 mm。升降编码器测位移，夹垫与外部相机分别用承载力和物体高度佐证物体仍随夹爪抬起。三笔指令依次为 `[10,0]`、`[20,0]`、`[20,25]`。这些数值只适用于本合成夹具。

| 第三笔写入后的读数，单位依次为 mm、mN、mm | 实际执行 | 局部结果 | 下一步 |
| --- | --- | --- | --- |
| 只有写入，没有读数事件 | 未确认 | 未确认 | 等待，超时求助 |
| `[0,0,0]` | 未执行 | 未达到 | `unexecuted`，不能盲目重发 |
| `[25,0,0]` | 已执行 | 未达到 | 走事先约定的失败边，样例求助 |
| `[25,51,null]` | 已执行 | 缺测 | `unknown` |
| `[25,51,0]` | 已执行 | 矛盾 | `conflict` |
| `[25,51,24]` | 已执行 | 达到 | `finish`，另验是否持有指定物件 |

即使末次读数完全一致，也可能夹错相似物，或在下一时刻掉落。外部验收须另查身份、保持区间和全程约束。单次稍后复测只能说明该时刻。要承诺连续保持，需要覆盖整个区间的证据。

## 装载与执行边界

- **程序交付。** 按[交付](../../profiles/learning/authoring-v1.md)、[学习记录](../../profiles/learning/learning-v1.md)和[版本锁](../../profiles/runtime/lock-v1.md)保存作者、程序、参数、输入变换、标定、动作实现、验收器、旧版反例和目标平台的复测。程序摘要只固定本表，完整安装还需核对其余制品。对读包自带的 `pin` 仅用于离线比对，线上从可信安装取得期望值。新增观测或改变判据都要重新评估。换版不能继承旧调用、许可或结论。
- **实际使用。** `run` 在接入时关联 [Scope](../../profiles/runtime/scope-v1.md)、实际成员与来源、任务、授权、时间代次和存活依赖。写入前由原有唯一写入方重查 C3 与适用的 [Use](../../profiles/execution/use-v1.md) 条件。`written` 只描述该写入方的记录。即使另有 `ack`，仍要独立测得执行器运动和目标效果。`previous` 只用于计算下一条指令，不能充当位置读数。
- **原始证据。** 采集适配器打开 `proof` 指向的原件，核对原始来源、对象、用途、本次调用和实写、单位、误差、前后时刻与独立性。相对位移还须保存配对的起始测量。`sampled_ns` 指末端读数，不能把旧图换时间或重封装冒充独立来源。各通道分别新鲜也不能证明同时成立，跨时组合须另有同步或连续性依据。共用相机、时钟、布置表或错误物体标记时应追溯[共同依赖](../cooperation/peer.md)。无法核实的读数保留缺测。发出 `effect` 前收齐所有必需通道或明确缺测，禁止筛掉反例。示例只复算投影，不从名称或摘要断言真实性。
- **求助和后续。** 仅明确执行且目标未达到才可走已复核的失败边。写入结果未知、实际未动或传感不足不能推导可重试。局部 `ask`、`finish` 和 `ignored` 不会取消外部待写、停止在途动作、关闭来源或解除占用。宿主同步阻止迟写，继续监督残余、撤销及退出。可用时向仲裁器求助，期限已过或授权被撤销时执行独立保护。后到的事实仍入外部审计。独立目标验收、资源退出和物理清场各自取证。
- **预算。** 设节点数为 N、轴数为 A、次数上限为 L、单次最大读数槽数为 R。每帧至多访问 N 个节点，生成候选用 A 个轴计算。最多 L 次提议、L 份有效写入和 L 批效果，原件去重至多保存 L×R 个标识。计算容量须检查乘法溢出。散列表、线性扫描和固定存储各自报告成本。轮询、传输、阻塞、验收和外部采样不含在节点上限内。沉默时宿主也须驱动 `tick`，提前安排保护。工作量上界不证明硬实时或闭环稳定。

运行 `python3 -B -m unittest checks.test_routine` 可在协议仓独立核对样例与反例。对应的 Python 读端只使用标准库。
