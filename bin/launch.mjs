import { spawn, spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const bootstrap = fileURLToPath(new URL("./launch.py", import.meta.url));

function python() {
  const override = process.env.SCUT_COMSOL_PYTHON;
  const candidates = override ? [[override]] : process.platform === "win32"
    ? [["python"], ["py", "-3"], ["python3"]]
    : [["python3"], ["python"]];
  for (const [exe, ...flags] of candidates) {
    const result = spawnSync(exe, [...flags, "-I", "-c",
      "import sys; sys.exit(sys.version_info < (3, 11))"], { stdio: "ignore", windowsHide: true });
    if (result.status === 0) return [exe, ...flags];
  }
  throw new Error("Python 3.11+ required. Set SCUT_COMSOL_PYTHON to its executable path.");
}

export function launch(args) {
  try {
    const [exe, ...flags] = python();
    const child = spawn(exe, [...flags, "-E", "-P", "-B", "-X", "utf8", bootstrap, ...args],
      { stdio: "inherit", windowsHide: true });
    for (const signal of ["SIGINT", "SIGTERM"]) {
      process.once(signal, () => child.kill(signal));
    }
    child.once("error", (err) => { console.error(err.message); process.exitCode = 1; });
    child.once("exit", (code) => { process.exitCode = code ?? 1; });
  } catch (err) {
    console.error(err.message);
    process.exitCode = 1;
  }
}
