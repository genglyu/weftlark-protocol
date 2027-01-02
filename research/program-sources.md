# 可执行策略与代码演进的研究资料

[推荐实践](../guides/programs.md) · [信息流](../guides/flow.md) · [已有控制与协作参考](references.md)

2027-01-01 补充对照　[保留多种方法及事前选择](references.md#coverage)讨论何时值得继续优化。[从双重下降到程序合成](references.md#generalization)说明为什么不能只凭搜索空间或最终程序大小判断泛化。

[从转笔到步态](co-simulation.md)追踪另一种代码演进方式。开发时用固件、电气和物理模型查明下一版该改什么，运行时由局部程序持续利用反馈。参见[原帖、真机挑战、不同意见与工程先例](references.md#co-simulation)。

核阅于 2026-12-30。以作者原文、指定提交、论文、项目文档为主。下文对照**谁提出改动、什么被优化、在线依赖和验收缺口**。带年份的预印本按所示版本理解。文章或项目自报成绩只在各自条件下成立，本页不对不同任务的分数作横向排名。

<a id="counts"></a>

## 读懂两次零计数

2027-01-02 核阅[LaViRA 项目页](https://hongyuding.site/awesome-lavira/)和作者官网录像。以下是剪辑的播放位置。约 [29.7 秒](https://hongyuding.site/awesome-lavira/media/d_piper_tubes.mp4#t=29.73)时视觉模块在分辨管口，界面显示 `other`、`0 objects`，上层决定重试。约 [72.2 秒](https://hongyuding.site/awesome-lavira/media/d_piper_tubes.mp4#t=72.2)时显示 `inventory`、`0 objects`，上层同时判断三支管均在架中并宣布完成。两次问题和画面不同。抽出相同数字不足以复现决策，也无法凭此认定系统误判。

另读该团队的 **Franka 抓放**代码。程序会[记住反复失败的位置](https://github.com/Darkness-hy/ultra-lavira-code/blob/ebb6a6e76be060b5dbccfde507083554f8e8fa59/ultra_lavira/agent.py#L630-L635)，在[排序时跳过相邻对象](https://github.com/Darkness-hy/ultra-lavira-code/blob/ebb6a6e76be060b5dbccfde507083554f8e8fa59/ultra_lavira/grasp_geom.py#L597-L612)。候选为空时，[一种分支结束循环](https://github.com/Darkness-hy/ultra-lavira-code/blob/ebb6a6e76be060b5dbccfde507083554f8e8fa59/ultra_lavira/agent.py#L506-L520)，[连续观察分支可以等待](https://github.com/Darkness-hy/ultra-lavira-code/blob/ebb6a6e76be060b5dbccfde507083554f8e8fa59/ultra_lavira/agent.py#L443-L470)。不能推断 Piper 使用了同一程序。[Completion 1](../profiles/execution/completion-v1.md)把这个边界转成可移植的合成反例，保留原工单中的被跳过对象。

## 一　沿着 365 字节找到原始实验

**先看三个文件。** [任务说明](https://github.com/Trinkle23897/beating-neural-nets/blob/e474aa969ba603e232554e2f2ac97b1f5824fb5d/prompts/unitree/TASK.md)给出搜索可见的接口和规则，[策略](https://github.com/Trinkle23897/beating-neural-nets/blob/e474aa969ba603e232554e2f2ac97b1f5824fb5d/unitree/365b.py)决定每拍发什么，[评测器](https://github.com/Trinkle23897/beating-neural-nets/blob/e474aa969ba603e232554e2f2ac97b1f5824fb5d/unitree/eval.py)计算是否过关。三者的职责完全不同。

| 资料 | 查到的事实 | 在织翎里对应的判断 |
| --- | --- | --- |
| Jiayi Weng，[Beating Neural Nets with Code，中文附录](https://trinkle23897.github.io/beating-neural-nets/#zh-appendix-unitree)，[工程目录](https://github.com/Trinkle23897/beating-neural-nets/blob/e474aa969ba603e232554e2f2ac97b1f5824fb5d/README.md) | 编程智能体使用自己的仿真轨迹，构造反馈并迭代程序。作者将这种做法称为 Heuristic Learning | 智能体、局部策略和评测器分别记版本、计算成本与输入权限。Everything as Code 是这里借鉴的工程原则 |
| [工作区生成脚本](https://github.com/Trinkle23897/beating-neural-nets/blob/e474aa969ba603e232554e2f2ac97b1f5824fb5d/prompts/unitree/prepare.py)及[实验约束](https://github.com/Trinkle23897/beating-neural-nets/blob/e474aa969ba603e232554e2f2ac97b1f5824fb5d/prompts/unitree/TASK.md) | 另导出名义模型、摩擦参数、场景接口和任务说明。目标与验收规则事先明确，允许自行从轨迹设计反馈。指定搜索不使用示范、现成奖励、神经网络和梯度下降 | 预训练模型仍参与编程。没有外给逐步奖励仍有目标和选优过程。开发者能看到的轨迹多于部署程序能看到的状态 |
| [原策略](https://github.com/Trinkle23897/beating-neural-nets/blob/e474aa969ba603e232554e2f2ac97b1f5824fb5d/unitree/365b.py)、[粗笔策略](https://github.com/Trinkle23897/beating-neural-nets/blob/e474aa969ba603e232554e2f2ac97b1f5824fb5d/unitree/365b-thick.py)与[解码说明](https://github.com/Trinkle23897/beating-neural-nets/blob/e474aa969ba603e232554e2f2ac97b1f5824fb5d/unitree/README.md) | 两份交付物各 365 个 UTF-8 字节，内含 8 × 22 个量化位置目标。一次带噪相对高度和轴向投影确定起拍，之后按 20 ms 节拍重复 48 拍，每个手型维持 6 拍 | 这部分对笔开环。执行器仍有位置反馈。压缩串能展开，阅读应以带单位的表及相位规则为准。字节数不含仿真器、运行时、驱动、监视和评测器 |
| [CPU 评测器](https://github.com/Trinkle23897/beating-neural-nets/blob/e474aa969ba603e232554e2f2ac97b1f5824fb5d/unitree/eval.py)与[附录实验](https://trinkle23897.github.io/beating-neural-nets/#zh-appendix-unitree) | 固定腕随机落笔。须接触、60 秒不触地、至少 10 个有效净圈。反转抵消。作者在同一批 1,024 次释放上报告原笔 913，直径增加 10% 后原程序 869，调整后 923 | 成绩属于仿真。评测器可观察落地和笔轴。策略本身没在持续判断成功。默认 CPU 脚本另取 128 个起点，不能当成视频种子的逐例复现 |
| [适配记录](https://trinkle23897.github.io/beating-neural-nets/#en-appendix-unitree) | 1.3 秒指已知新直径后，读取原笔 8 秒模拟运动、重算目标并写出程序 | 只能引用为作者报告的改写耗时。首次搜索、采集、整批独立验证、设备部署和未知物性在线识别都不能按此估计 |
| 宇树 [Dex5-S Pen Spin](https://github.com/unitreerobotics/unitree_dex5s_pen_spin) | 官方 SuperMimic 路线学习示范跟踪。自由落笔后任意方式旋转是另一项任务 | 两者的起始条件、任务目标和训练分布不同。不得由自由落笔对照宣称一种训练或表示方法全面胜出 |

### 同一作者的跨任务证据

- [11 个 MuJoCo 任务](https://github.com/Trinkle23897/beating-neural-nets/blob/e474aa969ba603e232554e2f2ac97b1f5824fb5d/results/mujoco11.csv)与[逐场记录](https://github.com/Trinkle23897/beating-neural-nets/blob/e474aa969ba603e232554e2f2ac97b1f5824fb5d/results/mujoco-episodes.csv)采用选定的神经策略检查点对照。按作者表中 256 场均值的方向，启发式程序 7 项较高、1 项相等、3 项较低。HalfCheetah、Hopper、Humanoid 都提供了反例。没有统一训练成本和最强基线的保证。
- [围棋说明](https://trinkle23897.github.io/beating-neural-nets/#en-appendix-go)与[开发及留出表](https://github.com/Trinkle23897/beating-neural-nets/blob/e474aa969ba603e232554e2f2ac97b1f5824fb5d/results/go.csv)区分逐步问模型和让模型改写棋手。对 Pachi，直接下为 6/32，改写后的程序为 384/512。分母、开发预算和对手设置须保留。后者对另一个对手 KataGo S65M 的同档留出为 64/512。
- [ImageNet 说明](https://trinkle23897.github.io/beating-neural-nets/#en-appendix-imagenet)与[实验索引](https://github.com/Trinkle23897/beating-neural-nets/blob/e474aa969ba603e232554e2f2ac97b1f5824fb5d/README.md)报告 Top-1 为 66.0%，文中 AlexNet 和 ResNet-18 的参考值为 56.5% 和 69.8%。项目仍保留训练配方和参数。无梯度下降、无数据和无学习是三种不同主张。

### 从整篇文章读出的设计问题

2027-01-01 对照[翁家翌原文](https://trinkle23897.github.io/beating-neural-nets/)的定义、机器人设想、复现附录和[转笔任务原件](https://trinkle23897.github.io/beating-neural-nets/prompts/unitree/TASK.md)。这里将作者报告、作者推测和织翎的工程选择分开。

| 原文的例子 | 织翎可直接采用的原则 |
| --- | --- |
| 打砖块从追随目标改为估计落点，策略的结构可以随失败经验变化 | 同一动作接口允许替换判断程序，也能把昂贵推演改成一个简单预测。用出现过的反例检查修改是否有效 |
| MuJoCo 采用统一调用方式，各任务有自己的策略。附录还报告数值库的执行路径能改变结果 | 复用接口和动作库，逐任务锁定程序与运行环境。可读代码仍需数值与时间边界测试 |
| 视觉案例中程序设计特征和复查步骤，同时从数据拟合参数。CIFAR-100 有的版本还保存训练样本 | 将代码、表、数据依赖和生成代价一起计入制品。不能从代码行数推断在线开销或泛化能力 |
| 围棋保留搜索、自弈与局面统计，将反复推算得到的偏好留给下次使用 | 可以先学会筛选候选，保留必要时再推演的入口。单步评分和整局结果分别比较 |
| 转笔只给一次执行输入，开发者能读取模拟轨迹，定稿后另行验收 | 把练习时、策略执行时和监督时允许取得的信息分别列出。[组合示例](../examples/decisions/routine.md)另配执行与结果观测，属于织翎的扩展 |
| 提前为陌生楼梯编写程序并复用，是作者对机器人的设想。关于通用智能的讨论也属于推测 | 评估从发现问题、生成、试验、独立验收到可用版本的完整耗时。赶不上任务时限就保留现有许可边界 |

## 二　与织翎最接近的机器人研究

| 原始资料 | 算法把经验放在哪里 | 可用的设计及需另验的条件 |
| --- | --- | --- |
| [Code as Policies](https://code-as-policies.github.io/) · [论文](https://arxiv.org/abs/2209.07753) | 模型合成调用感知和控制接口、包含分支和反馈的程序 | 宿主给出有限端口。追踪每次外部调用和状态，生成程序不能自授执行权 |
| [Act-Observe-Rewrite](https://arxiv.org/abs/2603.04466) · 2026 预印本 | 在试次间使用视觉和结构化结果重写低层控制器，包含 robosuite 对照 | 保留导致改写的失败观测与修复前后的配对。改写和下次运行分开 |
| [ModuLoop](https://arxiv.org/abs/2606.03047) · 2026 预印本 | 将低层控制生成拆成模块，在运行中插入观测点帮助调试 | 限制观测点能看到什么、耗费多少时间，调试版与交付版都要可定位 |
| [Code to Control](https://arxiv.org/abs/2609.38733) · 2026 预印本 | LLM 设计反应式程序结构，黑盒无导数搜索调参数，决策时不再调 LLM | 与本次问题最接近。程序结构、参数和适用域分别记录。游戏与模拟任务的时延结果需在目标设备另测 |
| [URAI](https://arxiv.org/abs/2609.39018) · 2026 预印本 | 编程智能体造工具，执行智能体调用，可跨回合保留经验证的工具版本 | 对应 Robo Harness 的工具交付和复用。模型在线选择工具的频率与局部自主推进的次数分别统计 |
| [EmbodiedEvo](https://arxiv.org/abs/2610.18867) · 2026 预印本 | 把轨迹提炼成可复用程序与文字经验，比较跨场景复用及开销 | 可操作的技能与描述性知识分别留档。文中指出精细接触仍困难 |
| [LOGIC](https://arxiv.org/abs/2612.30258v2) · 2026 预印本 | 用几何假设组织程序搜索，再从试验选择几何解释、程序和控制参数 | 记录物体几何来源及不确定度。模拟器给的几何与 RGB-D 估计应分组 |
| [Anthropic 机器人评测](https://www.anthropic.com/research/claude-plays-robotics) · 实验室报告 | 比较直接给动作、编写控制程序、训练策略与高层指令，覆盖多种任务 | 按动作抽象层次和任务交叉对照。不能将某一种接口下的结果归结为模型本身的固定能力 |

## 三　程序、训练和混合路径各有先例

| 原始资料 | 方法及其边界 |
| --- | --- |
| [Programmatically Interpretable Reinforcement Learning](https://proceedings.mlr.press/v80/verma18a.html) · ICML 2018 | 使用神经策略引导结构化程序搜索。可解释的部署表示可以来自训练 |
| [Verifiable Reinforcement Learning via Policy Extraction](https://arxiv.org/abs/1805.08328) · 2018 | 将策略提取成决策树以便检查性质。若提取是近似的，要检查提取错误和新策略的独立性质 |
| [Learning to Synthesize Programs as Interpretable and Generalizable Policies](https://arxiv.org/abs/2108.13643) · 2021 | 在程序表示上学习与搜索。可解释性受到可表达的原语和程序规模影响 |
| [Programmatic Imitation Learning](https://arxiv.org/abs/2303.01440) · 2023 | 从含噪、无动作标签的示范中学习程序。可以与无需示范的发现路线共用同一交付接口 |
| [Eureka](https://arxiv.org/abs/2310.12931) · 2023 | LLM 迭代的是奖励程序，随后由强化学习得到控制策略，也含转笔任务。必须说明写的是奖励、控制器还是验收器 |
| [OpenVLA](https://arxiv.org/abs/2406.09246) · 2024 与 [Diffusion Policy](https://arxiv.org/abs/2303.04137) · 2023 | 两种学习型动作生成路线。分别登记模型、输入、推理或采样设置和实际时限。可以保留模型做难以手写的部分 |
| [Voyager](https://arxiv.org/abs/2305.16291) · 2023 | 在 Minecraft 中积累可调用代码，借执行反馈改进。适合作为技能库的对照，不能据此推定实体设备的触发与退出能力 |

## 四　把搜索、控制与证据分别设计

**自动搜索。** [FunSearch](https://deepmind.google/blog/funsearch-making-new-discoveries-in-mathematical-sciences-using-large-language-models/) 以可执行评估筛选程序。[Evolution of Heuristics](https://proceedings.mlr.press/v235/liu24bs.html) 在描述和实现之间共同搜索。[AlphaEvolve](https://deepmind.google/blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/) 展示自动评估与演化改写的组合。这些工作为候选搜索提供了思路。机器人评分还应覆盖失败时的处置、中途违规、接触和未清占用，防止只优化末端分数。

**有结构的控制。** [行为树](https://arxiv.org/abs/1709.00084)适合显式表达条件、回退和动作切换。[动态运动基元综述](https://arxiv.org/abs/2102.03861)介绍带结构的运动生成与参数学习。可把动作表、控制方程和学习参数都做成可审查的交付物。[PLCopen 的 IEC 61131-3 导读](https://www.plcopen.org/standards/logic/iec-61131-3/)介绍控制器编程语言。现场已有的功能块可作为端口背后的实现，仍要说明边沿、保持、时序和复位语义。

**按代码管理。** [Terraform](https://developer.hashicorp.com/terraform/intro) 将所需基础设施写成声明。[OpenGitOps 原则](https://github.com/open-gitops/documents/blob/main/PRINCIPLES.md)讨论版本化的期望状态与持续核对。[Open Policy Agent](https://www.openpolicyagent.org/docs)分离规则决策与执行。织翎可借鉴声明、差异审查和独立判据。部署清单可以重新核对，抓握、喷射、脉冲等有物理副作用的命令却不能因未收到回执就自动重发。

## 五　确定性如何取得证据

| 核查对象 | 原始资料与可采用的做法 | 不能从中推定 |
| --- | --- | --- |
| 构建 | [Reproducible Builds 的定义](https://reproducible-builds.org/docs/definition/)要求给定源码、构建环境及指令后指定产物能按位复现 | 相同制品会收到相同输入，或者装载方已获批准 |
| 有序计算 | [Reactors](https://www2.eecs.berkeley.edu/Pubs/TechRpts/2020/EECS-2020-235.html) 与 [Lingua Franca 动作语义](https://www.lf-lang.org/docs/writing-reactors/actions/)区分逻辑事件和外界驱动的物理事件 | 同一逻辑顺序会在实际设备截止前完成 |
| 随机与数值 | [PyTorch 复现说明](https://docs.pytorch.org/docs/2.16/notes/randomness.html)和[确定性算法选项](https://docs.pytorch.org/docs/main/generated/torch.use_deterministic_algorithms.html)区分运行条件、算法和平台 | 所有神经网络都随机，或者固定种子就能跨平台逐位一致 |
| 动力学回放 | [MuJoCo 的可复现性说明](https://mujoco.readthedocs.io/en/3.6.0/computation/#reproducibility)讨论积分状态、求解初值、版本和接触误差放大。这是有关原理的参考，转笔评测器另锁定 3.15.0 | 不同引擎版本、时间步长或真实接触会给出同一结果 |
| 条件与时间 | [Kind 2 的契约检查](https://kind2-mc.github.io/docs/main/user/advanced-features/contract-check/)可以检查给定假设下契约能否实现，[UPPAAL](https://uppaal.org/)适合把超时、先后和并发写成带时钟的模型 | 模型已经完整描述所有设备和迟到路径 |
| 最坏执行时间 | [aiT 的方法说明](https://www.absint.com/ait/index.htm)以目标程序、缓存和流水线为分析对象。这里引用的是厂商对方法的说明 | Python 源码长度、循环次数或仿真耗时能直接证明端到端最坏时限 |

## 六　怎样筛选下一篇论文或演示

1. 算法获得了哪些先验、示范、评分接口、模拟真值与外部程序？最后一次评估是否真的留出？
2. 模型写的是控制律、工具、奖励、数据生成器、优化器还是判据？交付后哪些模型和外部服务仍在每一步参与？
3. 程序能否展开成可检查的输入、状态、参数和分支？更换硬件后有哪些前提需要重新取得？
4. 同一批起点里，改好多少，改坏多少？失联、错误测量、迟到和动作执行到一半的情况怎样处理？
5. 能否独立追到实际写入和效果？“确定”的对象究竟是源文件、构建结果、决策轨迹、完成时间还是物理成功率？

这份资料支持把程序化技能列为优先尝试的工程路径。程序搜索、技能库、模型写工具和执行监督都有先例。织翎可以检验的贡献在于，跨实现保留从交付、装载、运行权限到验收和回退的一整条证据，尤其是更新和成员变更后的反例。原创性和跨任务收益仍需单独评估。
