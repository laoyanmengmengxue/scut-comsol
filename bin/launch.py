"""Start the bundled Python implementation without importing from the caller's directory."""
import sys
from pathlib import Path


def launch():
    root = Path(__file__).resolve().parents[1]
    args = sys.argv[1:]
    if args == ["--version"]:
        import tomllib
        print(tomllib.loads((root / "pyproject.toml").read_text("utf-8"))["project"]["version"])
        return
    if args[:1] in (["demo"], ["examples"]):
        examples = {p.stem: p for p in (root / "examples").glob("*.flow")}
        if args == ["examples"]:
            print("\n".join(sorted(examples)))
            return
        if len(args) != 2 or args[0] != "demo" or args[1] not in examples:
            sys.exit("Use scut-comsol demo <name>. List bundled names with scut-comsol examples.")
        sys.argv[1:] = ["run", str(examples[args[1]]), "--export", "input"]
    if sys.argv[-1] == "mcp":
        from importlib.util import find_spec
        if find_spec("mcp") is None:
            sys.exit(f'MCP requires an extra. Run "{sys.executable}" -m pip install "mcp>=1.12,<2"')
    sys.path.insert(0, str(root))
    from scut_comsol import main
    main()


if __name__ == "__main__":
    launch()
