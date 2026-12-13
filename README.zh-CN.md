<h1 align="center"><img width="100%" src="assets/overview.png" alt="scut-comsol 0.2 · 面向 AI Agent 的 COMSOL 流体与传热建模"></h1>

<p align="center">
  <a href="#token-对比">Token</a> ·
  <a href="#快速开始">开始</a> ·
  <a href="#动态演示">演示</a> ·
  <a href="#工程示例">示例</a> ·
  <a href="#实验结果">实验</a> ·
  <a href="#仿真实例">图集</a> ·
  <a href="#文档">文档</a> ·
  <a href="README.md">English</a>
</p>

**scut-comsol** 让 Agent 用短指令建立 COMSOL 计算输入、调整参数和回退工况。单个文件可以用 CLI 检查，多轮修改通过 MCP 保留状态。有授权的 COMSOL 后端还能生成并回读 `.mph`。

**0.3 新增** [任务约束、局部修复与分阶段检索](docs/reference/repair.md)。首次提交失败后，Agent 可以只重发出错的行。服务端会复用未变的前段指令，并在交付前重新核对完整输入。

### 0.3 原生 Python API 与短指令

GPT-6.3 Astra 分别为三道题写了两套程序。圆柱与铜板通过双方静态检查。风道题的耦合属性名不同，单列在[逐题记录](bench/results/astra03.md)中。

| 共同匹配的两题 | 直接写 Python API | Flow 2 | 减少量 | 降幅 |
|---|---:|---:|---:|---:|
| 输出 Token | 1,559 | 382 | 1,177 | 75.5% |
| 总 Token（含缓存） | 49,013 | 48,257 | 756 | 1.5% |
| 提交用时 | 46.82 s | 19.19 s | 27.63 s | 59.0% |

每题各测一次，计时到提交程序。未启动 COMSOL，未验证实际网格和求解结果。首图与下表保留 0.2 的完整 JSON 基线，统计口径不同。

## Token 对比

三个模型各做三道流热建模题。九组配对均计入重试，统计到计算输入通过检查或用完三次机会。

| Token | 完整 JSON → scut-comsol | 节省量（降幅） |
|---|---:|---:|
| **输出** | **10,248 → 2,271** | **7,977（77.8%）** |
| 输入 | 593,361 → 451,038 | 142,323（24.0%） |
| **合计** | **603,609 → 453,309** | **150,300（24.9%）** |

首图的 **77.8%** 指模型输出降幅。输入包含缓存命中，整段会话总用量下降 **24.9%**。缓存命中情况不同，费用降幅需另算。

[Qwen 与 Astra 6.3 补测](#dsh-接入-mcp-前后) · [逐模型与逐任务对比](#实验结果) · [会话记录](bench/results/flow2.json) · [首图来源](assets/hero-sources.md)

## 快速开始

项目采用 [MIT 许可证](LICENSE)。安装 Node.js 20+、Python 3.11+ 和 Git 后，即可离线运行圆柱绕流示例。

```bash
npm install -g git+https://github.com/laoyanmengmengxue/scut-comsol.git
scut-comsol demo channel
```

看到 **`input_ready`** 和 **Re = 19.92016** 即表示输入检查通过。打开 `artifact` 指向的 JSON，可查看几何、物性、边界条件、网格和研究设置。`input_id` 是文件的 SHA-256。

<details>
<summary><strong>使用 Python 安装和接入 MCP</strong></summary>

在克隆的仓库目录中使用 Python 3.11+ 运行以下命令。MCP 客户端使用同一个 Python 解释器。

```bash
python -m pip install -e ".[mcp]"
scut-comsol run examples/channel.flow --export input
python examples/revise_channel.py
```

```json
{
  "mcpServers": {
    "scut-comsol": { "command": "python", "args": ["-m", "scut_comsol", "mcp"] }
  }
}
```

使用 npm 时，在目标环境中执行 `python -m pip install "mcp>=1.12,<2"`，将启动命令设为 `scut-comsol-mcp`，参数留空。[Windows 与虚拟环境配置](docs/agent-setup.md)

</details>

<details>
<summary><strong>查看 11 行圆柱绕流输入</strong></summary>

```text
flow 2 cylinder
param D=10[mm] U=0.002[m/s] rho0=998[kg/m^3] mu0=1.002[mPa*s]
rect r1 fluid 220[mm] 41[mm]
hole c1 dif1 fluid cylinder D 20[mm] 20[mm]
fluid water fluid rho0 mu0
laminar fluid
inlet inl1 inlet fluid.left U
outlet out1 outlet fluid.right 0
re D
mesh 5
steady
```

</details>

## 动态演示

**24 秒，两份圆柱绕流记录。** 前 12 秒回放 v0.1 如何生成未求解的 MPH 并重新打开核对。后 12 秒切换到独立的 DFG 基准案例，展示网格和稳态速度场。

[![圆柱建模需求、原生模型回读，以及独立 DFG 算例的 5,312 个三角形单元和稳态流场示踪](assets/demo.zh-CN.gif)](assets/demo.zh-CN.mp4)

[高清 MP4](assets/demo.zh-CN.mp4) · [解说与数据来源](assets/hero-sources.md#demo) · [建模输入](examples/cylinder.flow)

### 改一个参数，再撤销

> 把入口速度调到原来的两倍，几何和水的物性不变。看完新工况，再帮我恢复原来的设置。

在同一 MCP 会话载入 [channel.flow](examples/channel.flow)，用 `tx` 保存检查点。修改时，Agent 只需向 `eval` 提交两行。

```text
flow 2 edit
param U=0.004[m/s]
```

| 操作 | 当前版本 | 雷诺数 | 输入 SHA-256 前缀 |
|---|---|---:|---|
| 入口速度 0.002 m/s | 1 | 19.92016 | `3934814b3f3d` |
| 入口速度翻倍 | 2 | 39.84032 | `19a645af8570` |
| 拒绝版本 1 的过期提交 | 2 | 39.84032 | `19a645af8570` |
| 恢复检查点 | 3 | 19.92016 | `3934814b3f3d` |

[可运行的 MCP 示例](examples/revise_channel.py)会检查 `REVISION_CONFLICT` 回执，并逐字节比较回退后的输入和原始文件。全程无需启动 COMSOL。

## 工程示例

![柱阵列、散热翅片、微通道和四端口逆流换热的几何示意](assets/examples.png)

运行 `scut-comsol demo microchannels`，一条 `channels` 指令就在铜底板上定义八条水路、九条肋，并分配材料和端口。`scut-comsol examples` 可列出全部 12 个输入。上图为几何示意。

| 场景 | 可运行的输入 | 重点设置 |
|---|---|---|
| 内流与绕流 | [圆柱](examples/channel.flow) · [阵列](examples/array.flow) · [湍流](examples/rans.flow) | 命名边界、局部加密、边界层、瞬态 BDF |
| 固体导热 | [铜板](examples/slab.flow) · [翅片](examples/fins.flow) | 热载荷、材料物性、重复几何 |
| 共轭传热 | [风道](examples/duct.flow) · [微通道](examples/microchannels.flow) · [逆流换热](examples/counterflow.flow) | 单向与双向耦合、冷热四端口、分离求解器 |
| 两相与储热 | [相场](examples/phasefield.flow) · [固液相变](examples/pcm.flow) | 不混溶流体、潜热、停止条件 |

### 七个工程示例的代码 Token 对比

下表对比工程短指令与其展开后的紧凑 JSON。两条路径分别校验，交付的冻结文件逐字节一致。这里统计的是 **代码文本长度**，七例尚未进行独立模型生成测试或 COMSOL 原生验收。

| 示例 | 完整 JSON | 短指令 | 节省量 | 降幅 |
|---|---:|---:|---:|---:|
| [圆柱阵列、局部加密和边界层](examples/array.flow) | 3,178 | 144 | 3,034 | 95.5% |
| [9 片铝翅片导热](examples/fins.flow) | 1,310 | 103 | 1,207 | 92.1% |
| [铜底板上的 8 条并联微通道](examples/microchannels.flow) | 6,164 | 156 | 6,008 | 97.5% |
| [四端口逆流换热与分离求解](examples/counterflow.flow) | 1,371 | 259 | 1,112 | 81.1% |
| [Spalart–Allmaras 湍流与瞬态 BDF](examples/rans.flow) | 863 | 155 | 708 | 82.0% |
| [两种不混溶流体的相场传热](examples/phasefield.flow) | 952 | 225 | 727 | 76.4% |
| [固液相变储热与停止条件](examples/pcm.flow) | 682 | 144 | 538 | 78.9% |

微通道示例用一条 `channels` 指令生成八条流道、九条肋、材料和端口。读取状态时，`summary` 返回 91 token 的摘要，完整几何回执为 4,299 token。需要核对坐标和全部选区时仍应查看几何明细。

[测量记录](bench/results/controls.json) · [复现脚本](bench/measure_controls.py)

### 选择交付内容

| 请求目标 | 交付物 | 所需环境 |
|---|---|---|
| `input` | 通过检查的 JSON 与 SHA-256 | 默认开启，只需 Python 后端 |
| `mph` | 未求解模型及回读记录 | 已授权的 COMSOL 6.3、MPh 与 `--native build` |
| `solved_mph` | 执行指定研究后的模型 | 同一后端，开启 `--native solve`，案例模式为 `solve` |

Flow 2 默认生成仅建模工况。[原生后端配置](docs/agent-setup.md#native-comsol-backend)说明如何显式开启执行，[模型生命周期](docs/architecture.md)说明各步能验证什么。

## 实验结果

### Agent 模型表现

三个模型各完成圆柱绕流、铜板导热和共轭传热风道。六个会话共九组配对，**首次通过从 6/9 提高到 9/9**。完整 JSON 流程最多提交三次后通过 8/9。每组只测一次，计时包含重试，不含 COMSOL 建模和求解。

![三个模型的会话输出 token 对比](assets/session-tokens.png)

### 各模型输出 Token

| 模型 | 完整 JSON | scut-comsol 0.2 | 节省量 | 降幅 | 压缩倍数 |
|---|---:|---:|---:|---:|---:|
| GPT-6.2 Sol | 3,302 | 683 | 2,619 | 79.3% | 4.83× |
| GPT-6.2 Astra | 2,203 | 579 | 1,624 | 73.7% | 3.80× |
| GPT-6 Sol | 4,743 | 1,009 | 3,734 | 78.7% | 4.70× |
| **合计** | **10,248** | **2,271** | **7,977** | **77.8%** | **4.51×** |

### 三题建模输入准备时间

| 模型 | 完整 JSON | scut-comsol 0.2 | 提速 |
|---|---:|---:|---:|
| GPT-6.2 Sol | 78.53 s | 34.43 s | **2.28×** |
| GPT-6.2 Astra | 67.75 s | 23.21 s | **2.92×** |
| GPT-6 Sol | 127.54 s | 27.24 s | **4.68×** |
| **各模型计时之和** | **273.82 s** | **84.88 s** | **3.23×** |

### GPT-6.2 Astra 分任务实测

| 建模任务 | 完整 JSON | scut-comsol 0.2 | 任务输出 token |
|---|---:|---:|---:|
| [圆柱绕流](examples/channel.flow) | 20.38 s | **8.73 s** | 649 → 160 |
| [三维铜板导热](examples/slab.flow) | 17.89 s | **6.36 s** | 582 → 131 |
| [流固共轭传热](examples/duct.flow) | 29.48 s | **8.12 s** | 878 → 201 |

### 逐任务输出 Token（含修复）

下表只统计各题提交和修复时的输出。上面的会话统计还包括开场请求和收尾回复。

| 模型 | 任务 | 完整 JSON | 短指令 | 节省量 | 降幅 |
|---|---|---:|---:|---:|---:|
| GPT-6.2 Sol | 圆柱绕流 | 822 | 175 | 647 | 78.7% |
| GPT-6.2 Sol | 铜板导热 | 1,291 | 162 | 1,129 | 87.5% |
| GPT-6.2 Sol | 共轭传热 | 1,088 | 251 | 837 | 76.9% |
| GPT-6.2 Astra | 圆柱绕流 | 649 | 160 | 489 | 75.3% |
| GPT-6.2 Astra | 铜板导热 | 582 | 131 | 451 | 77.5% |
| GPT-6.2 Astra | 共轭传热 | 878 | 201 | 677 | 77.1% |
| GPT-6 Sol | 圆柱绕流 | 1,542 | 270 | 1,272 | 82.5% |
| GPT-6 Sol | 铜板导热 | 1,901 | 250 | 1,651 | 86.8% |
| GPT-6 Sol | 共轭传热 | 1,118 | 335 | 783 | 70.0% |

GPT-6 Sol 的完整 JSON 铜板案例三次提交均未通过，表内计入了三次输出。

[九组配对实验](bench/results/flow2.md) · [22 次提交与用量](bench/results/flow2.json)

### DSH 接入 MCP 前后

DSH 负责 Agent 的对话和工具调用，scut-comsol 负责检查、冻结和交付计算输入。两款 Qwen 各做圆柱绕流、铜板导热和风道共轭传热三题。无工具组直接交文本，实验组只能调用 scut-comsol 的四个工具。两组都禁用了旧 MCP。

| 模型 | 模式 | 通过 | 秒 | 输出 Token | 总 Token | 缓存输入 |
|---|---|---:|---:|---:|---:|---:|
| Qwen3.8 Flash Q8 | JSON · 无工具 | 0/3 | 55.708 | 1,771 | 4,358 | 0 |
| Qwen3.8 Flash Q8 | Flow 2 · 无工具 | **2/3** | 32.454 | 422 | 3,942 | 0 |
| Qwen3.8 Flash Q8 | Flow 2 · MCP | 1/3 | 59.124 | 1,198 | 15,886 | 8,601 |
| Qwen4-35B Q8 | JSON · 无工具 | 0/3 | 29.882 | 2,759 | 5,382 | 0 |
| Qwen4-35B Q8 | Flow 2 · 无工具 | 0/3 | 12.997 | 445 | 4,001 | 0 |
| Qwen4-35B Q8 | Flow 2 · MCP | 0/3 | 23.519 | 1,606 | 20,025 | 12,633 |

**这次接入 MCP 后，总 Token 上升。** 相比完整 JSON，Flash 和 Qwen4 的输出分别减少 32.4% 和 41.8%，多轮调用增加了输入。比较两行 Flow 2 可以单独看同一语法下接入工具的影响。三份文件通过哈希核验，其中一份符合题目全部检查项。无工具组计时到交回文本，随后离线评分。MCP 组计时包含检查和重试。每项只跑一次，失败也计入用量。

### GPT-6.3 Astra 补测

同样三题，完整 JSON 和 Flow 2 最终都通过 3/3。输出从 **1,845 降至 654（节省 64.6%）**，含缓存的总 Token 从 146,282 降至 117,835。首次 JSON 会话耗时 403.11 秒，其中首题等待异常。独立复测 JSON 用了 66.95 秒、2,361 输出 Token。Flow 2 用了 21.95 秒。这里比较两种输入写法，单独统计，不计入首图九组数据。

[逐题用时、用量与失败原因](bench/results/agent-inputs.md) · [DSH 记录](bench/results/dsh.json) · [Astra 记录](bench/results/astra63.json)

### 原生建模与回读

| 案例 | 冷启动 | 复用会话 | 回读检查 |
|---|---:|---:|---|
| 圆柱绕流 | 12.949 秒 | **1.869 秒** | 进出口和稳态研究 |
| 铜板导热 | — | **4.388 秒** | 热边界和 4,815 个网格单元 |

上述[历史 v0.1 记录](bench/results/README.md#native-build)来自 Linux 双核 COMSOL 6.3 工作进程。每个时间对应一次导出、保存和重新打开，三个文件均确认未求解。独立实验室复现仍待完成。

<details>
<summary><strong>跨实验室结果与复现方案</strong></summary>

| 环境 | 对比内容 | 结果 |
|---|---|---|
| 内部 Windows | 旧 MCP 与现框架，建模后两次改参 | [输入一致](bench/results/README.md#tool-replay) |
| 内部 0.2 测试 | 完整 JSON 与短指令 | [九组配对](bench/results/flow2.md) |
| 内部旧版测试 | 旧 MCP 与现框架 | [六个会话](bench/results/agent-first-build.md) |
| 内部 Linux | 冷启动与复用会话 | [模型回读](bench/results/README.md#native-build) |
| 独立实验室 | 直接 API 与框架 | [待复现](bench/README.md#cross-lab-replication) |

</details>

## 仿真实例

### 从二维拓扑到三维冷板

FIM-251 有 80 个内部铜岛。动图展示水流在流道中面如何分流和汇合。[26 秒三维巡览](assets/fim-251.zh-CN.mp4)会翻到底面看热点，再分层对照铜结构、流速和温度。

[![FIM-251 三维冷板与流道中面示踪点](assets/fim-251.zh-CN.gif)](assets/fim-251.zh-CN.mp4)

几何采用原始仿真轮廓。速度和温度来自同一份三维 COMSOL 存档，原工况能量相对残差为 5.44%。[取样位置与适用范围](assets/hero-sources.md#fim-251)

### 三种设计对照

**三套拓扑优化冷板** · 按列对照铜件、流道中面速度与受热面温度。三组入口速度均为 0.01 m/s。铜件含加工调整，场数据来自原设计的历史 COMSOL 求解，与框架测试分开记录。

![铜件三维结构与流道中面速度](assets/cold-plates.png)

![三套拓扑优化冷板受热面温度对比](assets/plate-temperature.png)

白色十字标记采样温度最高的位置。[场数据说明与原件校验值](assets/hero-sources.md)

<details>
<summary><strong>更多 COMSOL 原图 · 温度切片与浸液结构位移</strong></summary>

<p align="center">
  <a href="assets/cases/temperature-slice.png"><img src="assets/cases/temperature-slice.png" alt="COMSOL temperature slice" width="46%"></a>
  <a href="assets/cases/bridge-displacement.png"><img src="assets/cases/bridge-displacement.png" alt="COMSOL x-displacement at 220 kHz" width="51%"></a>
</p>

**左图**为三维流道模型的温度切片，**右图**为 220 kHz 下浸液结构的 X 向位移。这两张 COMSOL 原图用于定性展示。以上历史案例均未计入 Agent 计时。[查看原图和数据来源](assets/hero-sources.md)

</details>

## 文档

[安装与后端](docs/agent-setup.md) · [指令语法](docs/reference/language.md) · [工程控制](docs/reference/controls.md) · [MCP 工具](docs/reference/api.md) · [框架结构](docs/architecture.md)

[Agent 指引](AGENTS.md) · [技能](SKILL.md) · [llms.txt](llms.txt) · [参与开发](CONTRIBUTING.md) · [路线图](ROADMAP.md) · [分发说明](NOTICE.md)
