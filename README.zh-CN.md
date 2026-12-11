# scut-comsol

面向 AI Agent 的 COMSOL 流热仿真框架。Agent 用 `.flow` 描述建模工况，用 MCP 检查阶段和修改状态，再按用户要求交付计算输入或 `.mph`。

<p align="center">
  <img src="assets/readme_hero.png" alt="scut-comsol 建模对照和流热仿真案例图集" width="100%" />
</p>

## Flow 2 首次建模

三个模型各用两条独立路径做圆柱绕流、铜板导热和流固共轭传热。每题最多提交三次，验收到冻结计算输入。

| 三题合计 | 首次通过 | 整个会话输出 token | 含缓存的总 token | 耗时 |
|---|---:|---:|---:|---:|
| GPT-6.2 Sol | 2 → 3 | 3,302 → 683 | 212,538 → 169,460 | 78.53 → 34.43 秒 |
| GPT-6.2 Astra | 3 → 3 | 2,203 → 579 | 145,490 → 141,151 | 67.75 → 23.21 秒 |
| GPT-6 Sol | 1 → 3 | 4,743 → 1,009 | 245,581 → 142,698 | 127.54 → 27.24 秒 |

左侧为原完整 JSON 流程，右侧为 Flow 2。合计输出减少 **77.8%**，总 token 减少 **24.9%**。这三道开发题各运行一轮，未启动 COMSOL。[逐题结果](bench/results/flow2.md) · [提交原文与用量](bench/results/flow2.json)

运行 `scut-comsol spec compact` 查看短指令。将[通道](examples/channel.flow)、[铜板](examples/slab.flow)或[风道](examples/duct.flow)的内容传给 `eval(code, revision=0, out="input")` 即可一次校验并冻结输入。需要实际建模时仍需单独授权原生执行。

## Flow 1 历史回放

| 同一圆柱工况 | 原有 MCP | scut-comsol |
|---|---:|---:|
| 工具定义 | 3,919 token | **293 token** |
| 从完整工况到冻结输入，含一次工具定义 | 5,303 token | **1,570 token** |
| 两轮修参及每轮输入交付 | 2,797 token | **1,141 token** |

两条 MCP 路线交付了逐字节一致的输入。在 COMSOL 6.3 原生验收中，`scut-comsol` 对同一圆柱工况首次构建耗时 12.949 秒，复用会话后重新构建并回读耗时 1.869 秒。铜板三维导热完成了未求解 `.mph` 回读和 4,815 个网格单元检查。独立实验室对照结果待复跑。 [测量记录](bench/results/README.md) · [横幅图源](assets/hero-sources.md)

```bash
python -m pip install -e .
scut-comsol spec
scut-comsol run examples/cylinder.flow --export input
```

基础路径支持离线校验，输出带哈希的冻结工况。使用持有许可的 COMSOL 6.3，可显式开启无解构建或求解交付。圆柱绕流和三维铜板导热可作为起步样例。

`eval` 执行声明，`inspect` 读取状态和按需字段，`tx` 管理检查点，`export` 交付指定产物。只修改一项时，Agent 可以提交局部更新并获得受影响的阶段。

## 项目案例

圆柱尾流的速度场来自既有的 DFG 2D-1、Re＝20 COMSOL 求解。图下沿保留坐标和速度单位。

<img src="assets/cases/dfg-cylinder-re20.png" alt="DFG Re 等于 20 的圆柱尾流速度场" width="100%" />

| 液滴通道速度场 | 波纹通道网格 |
|---|---|
| <img src="assets/cases/droplet-channel-velocity.png" alt="液滴通道 COMSOL 速度图" width="100%" /> | <img src="assets/cases/wavy-channel-mesh.png" alt="波纹流道 COMSOL 三角形网格" width="100%" /> |

可用 [铜板示例](examples/copper_plate.flow) 查看未求解建模的工况和命名选区。图里的历史求解案例与首次建模评测分别记录。 [图源](assets/hero-sources.md)

## Flow 1 子智能体首次建模实测

每个模型用两个独立子智能体，对同三题从零建模。下表为旧流程 → scut-comsol。

| 模型 | 首次通过（单位等价复核） | 三题总耗时 | 工具通信 token |
|---|---:|---:|---:|
| GPT‑6.2 Sol | 2/3 → 2/3 | 67.2 → 69.8 秒 | 4,226 → 4,177 |
| GPT‑6.2 Astra | 2/3 → 2/3 | 66.3 → 78.1 秒 | 4,130 → 4,161 |
| GPT‑6.0 Sol | 1/3 → 1/3 | 257.4 → 192.3 秒 | 8,332 → 6,353 |

首次建模只验收到冻结计算输入。逐题用时、严格字段分数及等价单位复核均已留档。 [完整结果](bench/results/agent-first-build.md)

[英文主页](README.md) · [架构](docs/architecture.md) · [MCP 安装](docs/agent-setup.md) · [实验协议](bench/README.md) · [路线图](ROADMAP.md)
