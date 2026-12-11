---
name: scut-comsol
description: Prepare, revise, and deliver COMSOL fluid and thermal simulation models with a declarative CLI and MCP workflow.
---

Use the [setup guide](docs/agent-setup.md) to locate the runtime. Obtain the starting revision with `inspect` and use `eval` for modeling or correction. For flow and heat cases, read `inspect(section="quick")` and request focused [engineering instructions](docs/reference/controls.md) through `topics` and send Flow 2 with `out="input"` for one-call input delivery. Use Flow 1 for advanced controls. Use `tx` to checkpoint an accepted state and `export` at the requested delivery target. Keep native execution permissions explicit.

Use the [language reference](docs/reference/language.md) and the [tool reference](docs/reference/api.md) for arguments. The [examples](examples) show a complete cylinder flow input and copper plate model input.
