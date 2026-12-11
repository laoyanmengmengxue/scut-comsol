# scut-comsol

面向 AI Agent 的 COMSOL 流热仿真框架。Agent 用 `.flow` 描述建模工况，用 MCP 检查阶段和修改状态，再按用户要求交付计算输入或 `.mph`。

<p align="center">
  <img src="assets/readme_hero.png" alt="scut-comsol 建模对照和流热仿真案例图集" width="100%" />
</p>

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

[英文主页](README.md) · [架构](docs/architecture.md) · [MCP 安装](docs/agent-setup.md) · [实验协议](bench/README.md) · [路线图](ROADMAP.md)
