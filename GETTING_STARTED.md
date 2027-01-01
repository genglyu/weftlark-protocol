# 用四条轨迹读懂织翎协议

[首页](README.md) · [规范](SPEC.md) · [字段](wire.json) · [案例](suite.json) · [路线图](ROADMAP.md)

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

## 接上自己的适配器

1. 按 [wire.json](wire.json) 严格解析。保留采样时刻与到达时刻，纳秒字段按十进制字符串读取。拒绝重复键、未知字段和隐式类型转换。
2. 把状态保存在资源端。按顺序处理事件，检查委托、代次、观测、期限和轴限制。为测试注入一个只记录写入的设备。案例输入不可直连驱动。
3. 每收到一行就答复一行并刷新输出。日志放在标准错误。检查器会为每条轨迹启动新进程。下面的 `./my-adapter` 由实现者提供。

```sh
python3 -B conformance.py --case C1-01 -- ./my-adapter
python3 -B conformance.py -- ./my-adapter
python3 -B -m unittest discover -s .
```

前两条验证你的实现。最后一条只检查本仓材料和工具。还没有适配器时，可使用[官方框架](https://github.com/genglyu/weftlark-framework)的 `weftlark-replay`，先核对两边的协议提交相同。

## 选择扩展和记录结果

| 问题 | 阅读入口 | 必留的反例 |
| --- | --- | --- |
| 实测与推演混用 | [Scope](SCOPE.md)、[预测](FORECAST.md) | 上次运行的真值被当成本次测量 |
| 设备替换或插件停止 | [能力](CAPABILITY.md)、[成员](MEMBERSHIP.md)、[组件](COMPONENT.md) | 同名新设备继承旧调用或未解除的占用 |
| 跨设备延迟与撤销 | [使用前复核](USE2.md)、[切换](TRANSITION.md) | 检查时合格，提交前条件已经变化 |
| 代码演进和迁移 | [版本锁](LOCK.md)、[学习](LEARNING.md)、[配对复核](COMPARISON.md) | 总分上升，旧任务退步或只因换了执行者 |

报告列出协议和案例提交、适配器提交、已选扩展、运行命令、通过与失败的分母、首个偏差事件、预期值和实际值。时间、来源或退出证据缺失时保留未知。对外发布前将现场记录缩为可公开的合成反例。
