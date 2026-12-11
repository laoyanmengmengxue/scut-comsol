# Contributing

Keep changes small enough to review with a concrete `.flow` case. Include the expected engineering behavior, the delivery target, and the verification command. For a native issue, give the COMSOL version, modeling stage, and whether the job requested a solve.

```bash
python -m pip install -e '.[mcp]'
python -m unittest discover -s tests
python scripts/smoke_mcp.py
```

Software checks run with native execution disabled. Use an authorized COMSOL environment to verify the native path. For experiment changes, follow the [protocol](bench/README.md) and keep recorded measurements distinct from the software checks.
