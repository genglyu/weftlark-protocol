# 可选协议 · Profiles

[首页](../README.md) · [基础行为](../SPEC.md) · [如何组合](../examples/README.md) · [机器索引](../reference/topics.json)

先说明基础版本，再按端口列出双方实际支持的扩展及版本。下面按接入问题分组。分组方便检索，具体依赖和拒绝条件见各项正文。只读端可以只交换观测。会写入的端口还要单独核实委托、时限、否决与退出。

## 运行边界和发现 · runtime

| 要确认的事实 | 阅读顺序 |
| --- | --- |
| 这条记录来自哪次运行，能否用在这里 | [Scope 1](runtime/scope-v1.md) 区分实测、推演和回放，再用 [Lock 1](runtime/lock-v1.md) 固定参与的内容和版本 |
| 设备承诺什么，这次组合实际选了谁 | [Capability 1](runtime/capability-v1.md) 匹配端口和依赖，[Capability Set 1](runtime/capability-set-v1.md) 记录承诺的新增、收窄与退役 |
| 同名替换后还有谁没退出 | [Component 1](runtime/component-v1.md) 管软件实例的调用和清理，[Membership 1](runtime/membership-v1.md) 管成员代次、组合失效和各端退出 |

## 现场使用和交接 · execution

| 接入问题 | 约定 |
| --- | --- |
| 第一次写入及后续监督分别依据什么 | [Use 1](execution/use-v1.md) 给出逐项复核。[Use 2](execution/use-v2.md) 增加连续证据与写入前保护。双方预先选定版本，旧记录缺失的证明保持未知 |
| 何时重新观察，如何发现实际效果偏离预测 | [Sampling 1](execution/sampling-v1.md) 分开采集、使用和干预期限。[Residual 1](execution/residual-v1.md) 冻结预测后再核对实测 |
| 怎样核对同一问题的多拍读数 | [Evidence Window 1](execution/evidence-window-v1.md) 先核实来源、时刻与相位，再看所有相容解释是否一致 |
| 计划变更或尝试失败后怎么办 | [Transition 1](execution/transition-v1.md) 核对保持、切换及交接。[Recovery 1](execution/recovery-v1.md) 在原任务预算内从当前状态补救 |
| 候选已空，怎样核实所有目标都已达成 | [Completion 1](execution/completion-v1.md) 对照冻结清单，用逐件结果和独立的范围覆盖见证给 C4 提供目标项 |

## 推演和决策 · planning

[Deliberation 1](planning/deliberation-v1.md) 分开跟踪执行器与任务对象，给推理、后续行动、验收和保全留时间。已有满足需求的方案时结束可选搜索。

[Hypothesis 1](planning/hypothesis-v1.md) 核对同一动作在各个可能工况下是否有合格模型支持、是否存在反证。模型换版时同时查历次成功中的退步。

[Sensor View 1](planning/sensor-view-v1.md) 限定同步仿真中每个接收者能得到的仪器读数，隐藏世界参数，分开推演、传感验收和事后评分。

[Forecast 1](planning/forecast-v1.md) 记录推演起点、候选、有效期和后续实测。[Abstraction 1](planning/abstraction-v1.md) 检查简化表征能否支持这次选择。任务变化时，需要复核省略的信息是否会改变结论。参见[表征研究](../research/references.md#abstraction)。

[Reconsideration 1](planning/reconsideration-v1.md) 限制一条经验能让接收者把可选方法推迟多少次、多久。转发无权延长。保护最后一种可行组合，单列付不起和不知道。

## 行为演进 · learning

- **从哪里来，谁能采纳。** [Authoring 1](learning/authoring-v1.md) 记录工作区的候选交付。[Learning 1](learning/learning-v1.md) 记录练习、复测、采纳与回退。
- **哪些可以迁移。** [Collective 1](learning/collective-v1.md) 保留主体、角色和组合。[Identification 1](learning/identification-v1.md) 分离共享辨识方法、本机拟合与独立见证。
- **改写内部模型时还需要哪些读数。** [Model Revision 1](learning/model-revision-v1.md) 限定查询时能看到的历史，对比旧版、屏蔽新增读数的新版和完整新版。
- **原有任务有没有退步。** [Comparison 1](learning/comparison-v1.md) 在同一起点分别统计挽回、损失和未知。
- **改了动作和验收，哪一项起作用。** [Cross Review 1](learning/cross-review-v1.md) 让两版验收读取同一轨迹，按独立裁判结论分开统计误放、误拒和未知。

## 找到一项约定的配套材料

从协议仓根运行。第一条列出正文、数据和检查入口，第二条列出可回放的 Use 2 案例。

```sh
python3 -B reference.py --topic use-v2
python3 -B conformance.py --use2 --list
```
