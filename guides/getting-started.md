# 用四条轨迹读懂织翎协议

[首页](../README.md) · [规范](../SPEC.md) · [字段](../base/wire.json) · [案例](../base/suite.json) · [路线图](../ROADMAP.md)

Weftlark 0.2 defines observable decisions for one resource per trace. Start with Git and Python 3.10+. Each adapter starts with a clean state, reads JSON Lines from standard input and produces one reply per event. A simulated write provides no evidence that hardware moved.

## 先看一次正常动作

```sh
git clone https://github.com/genglyu/weftlark-protocol.git
cd weftlark-protocol
git rev-parse HEAD
cat VERSION
python3 -B conformance.py --lint
python3 -B conformance.py --case C1-01 --emit
python3 -B conformance.py --case C1-01 --expect
```

两组输出按行对应。前一组是送到适配器的输入，后一组是独立编写的预期结果。此时还没有运行待测控制器。

资源 `R` 有一个名为 `forward` 的速度轴。先读配置、任务 `T42` 和第 7 代委托，再看四个位置。

| 事件 | 应能解释的决定 |
| --- | --- |
| `observe` 与 `propose` | 候选指向刚收到的采样。此时没有写入 |
| `commit` | 第 1 号候选经资源端检查后产生一次模拟写入，数值为 10，结束时刻为 5 ns |
| `ack` 与 `finish` | 回执到达时仍为 `running`。技能报完工后进入 `retiring`，此时 `outcome` 仍为 `unknown` |
| 效果、核验、退出 | 有独立效果证据后，`verify` 将 `outcome` 置为 `success`。交还资源另需退出事实，直到 `exit` 后 `phase` 才为 `closed` |

这些纳秒数用来暴露边界条件。实际驱动应根据硬件时钟、误差和响应特性确定期限。

## 改变一个条件

想把这些轨迹接成程序，先看[滑台的反馈、无进展处置和验收来源](../examples/decisions/feedback.md)。[Rust 独立示例](https://github.com/genglyu/weftlark-rust/tree/main/examples/feedback)用模拟执行器运行同一组条件。

```sh
for case_id in C2-01 C3-01 C4-01
do
  python3 -B conformance.py --case "$case_id" --emit
  python3 -B conformance.py --case "$case_id" --expect
done
```

* **C2-01 求助后继续。** 回复只把技能带到复核阶段。新观测与恢复判断通过后才有第二次写入。
* **C3-01 回信前撤销。** 同一个建议这次返回 `wrong_phase`。核对旧任务没有被重新唤醒，已发动作的后续证据仍可归档。
* **C4-01 有回执但缺效果。** 结尾为 `missing_proof`。轨迹截断时仍无依据宣称成功或清场。

## 怎样读机器资料

用 Python 标准库查询当前提交。只读命令不会启动控制器或访问设备。

```sh
python3 -B reference.py --catalog
python3 -B reference.py --operation commit
python3 -B reference.py --case T-09
python3 -B reference.py --case W-02
```

从 [基础操作表](../reference/OPERATIONS.md) 或 `--catalog` 选操作。`--operation` 给出允许的角色、每个字段的类型和一份成功案例的位置。`example.step` 从 1 起算。每条案例保留 `steps[].line` 的原始输入文本和 `steps[].expected` 的独立预期。测试负例时将文本直接写入适配器，每条追加一个换行。重新序列化会丢失重复键等错误。

| 核对顺序 | 例子 | 实际需要的证据 |
| --- | --- | --- |
| 原始 JSON 行 | W-02 中的 `1.0` 和重复字段 | 解析前后保留字面量与键的唯一性。[JSON Schema 的整数](https://json-schema.org/draft/2020-12/json-schema-validation#section-6.1.1)允许小数部分为零的数值，本协议要求整数字面量 |
| 解析后的对象 | 空输入表可用，空执行轴表不可用 | [输入](../reference/event.schema.json)与[输出](../reference/reply.schema.json)是各自独立的 JSON Schema Draft 2020-12 文件。没有统一的最大轴数 |
| 角色与状态 | T-09 第 5 步的 `commit` | 合法角色名仍可能无权提交。按前缀重放，比较 `wrong_role` 与空写入 |
| 执行效果 | C4-01 有回执 | 缺少效果记录时仍为 `unknown`。结构检查和案例回放都不能证明实物运动 |

目录格式版本 `format` 与基础协议版本 `base` 分开。当前导出只覆盖基础版，Scope 等扩展继续使用各自的规范和检查入口。开发者改动源材料后运行 `python3 -B reference.py --write`，评审生成差异，随后用 `python3 -B reference.py --check` 核对。生成器不会改写案例预期。

## 接上自己的适配器

1. 按 [wire.json](../base/wire.json) 严格解析。保留采样时刻与到达时刻，纳秒字段按十进制字符串读取。拒绝重复键、未知字段和隐式类型转换。
2. 把状态保存在资源端。按顺序处理事件，检查委托、代次、观测、期限和轴限制。为测试注入一个只记录写入的设备。案例输入不可直连驱动。
3. 每收到一行就答复一行并刷新输出。日志放在标准错误。检查器会为每条轨迹启动新进程。下面的 `./my-adapter` 由实现者提供。

```sh
python3 -B conformance.py --case C1-01 -- ./my-adapter
python3 -B conformance.py -- ./my-adapter
python3 -B -m unittest discover -s .
```

前两条验证你的实现。最后一条只检查本仓材料和工具。还没有适配器时，可使用[官方框架](https://github.com/genglyu/weftlark-rust)的 `weftlark-replay`，先核对两边的协议提交相同。

## 选择扩展和记录结果

| 问题 | 阅读入口 | 必留的反例 |
| --- | --- | --- |
| 实测与推演混用 | [Scope](../profiles/runtime/scope-v1.md)、[预测](../profiles/planning/forecast-v1.md) | 上次运行的真值被当成本次测量 |
| 设备替换或插件停止 | [能力](../profiles/runtime/capability-v1.md)、[成员](../profiles/runtime/membership-v1.md)、[组件](../profiles/runtime/component-v1.md) | 同名新设备继承旧调用或未解除的占用 |
| 跨设备延迟与撤销 | [使用前复核](../profiles/execution/use-v2.md)、[切换](../profiles/execution/transition-v1.md) | 检查时合格，提交前条件已经变化 |
| 代码演进和迁移 | [版本锁](../profiles/runtime/lock-v1.md)、[学习](../profiles/learning/learning-v1.md)、[配对复核](../profiles/learning/comparison-v1.md) | 总分上升，旧任务退步或只因换了执行者 |

报告列出协议和案例提交、适配器提交、已选扩展、运行命令、通过与失败的分母、首个偏差事件、预期值和实际值。时间、来源或退出证据缺失时保留未知。对外发布前将现场记录缩为可公开的合成反例。
