# scut-comsol 0.2

面向 AI Agent 的 COMSOL 流体与传热建模框架。用短指令定义几何、材料、端口、物理场、网格和求解控制。框架展开配置并检查计算输入，原生建模和求解需单独开启。

[English](README.md) · [指令及适用范围](docs/reference/controls.md) · [完整实验](bench/results/flow2.md)

## Agent 模型表现

![三个模型的会话输出 token 对比](assets/agent-performance.png)

三个模型、六个独立会话，分别从零构建圆柱绕流、铜板导热和共轭传热风道。每题最多提交三次。原完整 JSON 流程首次通过 **6/9**，修复后通过 **8/9**。scut-comsol **首次通过 9/9**。计时截至冻结计算输入，未包含 COMSOL 原生建模或求解。

### 1. 模型实际输出 token

| 模型 | 完整 JSON | scut-comsol 0.2 | 压缩倍数 |
|---|---:|---:|---:|
| GPT-6.2 Sol | 3,302 | 683 | **4.83×** |
| GPT-6.2 Astra | 2,203 | 579 | **3.80×** |
| GPT-6 Sol | 4,743 | 1,009 | **4.70×** |
| **合计** | **10,248** | **2,271** | **4.51×** |

整段会话的模型输出减少 77.8%，已计入失败重试。含缓存输入的总 token 从 603,609 降至 453,309，减少 24.9%。

### 2. 三题建模输入准备时间

| 模型 | 完整 JSON | scut-comsol 0.2 | 提速 |
|---|---:|---:|---:|
| GPT-6.2 Sol | 78.53 s | 34.43 s | **2.28×** |
| GPT-6.2 Astra | 67.75 s | 23.21 s | **2.92×** |
| GPT-6 Sol | 127.54 s | 27.24 s | **4.68×** |
| **各模型计时之和** | **273.82 s** | **84.88 s** | **3.23×** |

### 3. GPT-6.2 Astra 分任务实测

| 建模任务 | 完整 JSON | scut-comsol 0.2 | 任务输出 token |
|---|---:|---:|---:|
| [圆柱绕流](examples/channel.flow) | 20.38 s | **8.73 s** | 649 → 160 |
| [三维铜板导热](examples/slab.flow) | 17.89 s | **6.36 s** | 582 → 131 |
| [流固共轭传热](examples/duct.flow) | 29.48 s | **8.12 s** | 878 → 201 |

![圆柱绕流、柱阵列、翅片、微通道与逆流换热器](assets/case-atlas.png)

上图将历史二维速度场投影到三维示意图，圆柱高度仅用于展示。下方四幅为几何预览。图中案例与计时任务分别记录。[原始图源](assets/hero-sources.md) · [22 次提交与用量](bench/results/flow2.json)

## 哪些流热建模任务能减少输入量

下表对比工程短指令与其展开后的紧凑 JSON。两条路径分别校验，交付的冻结文件逐字节一致。这里统计的是 **代码文本长度**，七例尚未进行独立模型生成测试或 COMSOL 原生验收。

| 示例 | 完整 JSON | 短指令 | 代码 token 降幅 |
|---|---:|---:|---:|
| [圆柱阵列、局部加密和边界层](examples/array.flow) | 3,178 | 144 | 95.5% |
| [9 片铝翅片导热](examples/fins.flow) | 1,310 | 103 | 92.1% |
| [铜底板上的 8 条并联微通道](examples/microchannels.flow) | 6,164 | 156 | 97.5% |
| [四端口逆流换热与分离求解](examples/counterflow.flow) | 1,371 | 259 | 81.1% |
| [Spalart–Allmaras 湍流与瞬态 BDF](examples/rans.flow) | 863 | 155 | 82.0% |
| [两种不混溶流体的相场传热](examples/phasefield.flow) | 952 | 225 | 76.4% |
| [固液相变储热与停止条件](examples/pcm.flow) | 682 | 144 | 78.9% |

微通道示例用一条 `channels` 指令生成八条流道、九条肋、材料和端口。读取状态时，`summary` 返回 91 token 的摘要，完整几何回执为 4,299 token。需要核对坐标和全部选区时仍应查看几何明细。

## 快速开始

```bash
python -m pip install -e .
scut-comsol spec quick
scut-comsol spec topics
scut-comsol run examples/counterflow.flow --export input
```

`eval(code, revision, out="input")` 一次完成校验与冻结。通过 `inspect` 按需读取指令和工况，`tx` 建立与恢复检查点，`export` 交付已授权的原生模型。

[扩展指令与边界](docs/reference/controls.md) · [七例测量记录](bench/results/controls.json) · [MCP 配置](docs/agent-setup.md) · [历史原生建模验收](bench/results/README.md) · [旧版对照结果](bench/results/agent-first-build.md)
