# scut-comsol

面向 AI Agent 的 COMSOL 流热仿真框架。Agent 用 `.flow` 描述建模工况，用 MCP 检查阶段和修改状态，再按用户要求交付计算输入或 `.mph`。

```bash
python -m pip install -e .
scut-comsol spec
scut-comsol run examples/cylinder.flow --export input
```

基础路径支持离线校验，输出带哈希的冻结工况。使用持有许可的 COMSOL 6.3，可显式开启无解构建或求解交付。圆柱绕流和三维铜板导热可作为起步样例。

`eval` 执行声明，`inspect` 读取状态和按需字段，`tx` 管理检查点，`export` 交付指定产物。只修改一项时，Agent 可以提交局部更新并获得受影响的阶段。

[英文主页](README.md) · [架构](docs/architecture.md) · [MCP 安装](docs/agent-setup.md) · [实验协议](bench/README.md) · [路线图](ROADMAP.md)
