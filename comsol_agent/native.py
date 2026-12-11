"""Isolate the optional COMSOL session from the MCP transport."""

import multiprocessing
import os
from pathlib import Path
from time import perf_counter

from comsol_workflow import WorkflowViolation, execute_comsol, start_comsol_client


class NativeSession:
    def __init__(self):
        self.client = None
        self.settings = None
        self.started = False

    def get_client(self, execution):
        settings = (execution.get("comsol_version", "6.3"), execution.get("cores"),
                    execution.get("mph_session", "platform-dependent"))
        if self.client is None:
            self.client = start_comsol_client(execution)
            self.settings = settings
            self.started = True
        elif self.settings != settings:
            raise ValueError("当前 COMSOL 会话已绑定版本、核数和会话类型。请用单独会话切换设置。")
        return self.client

    def build(self, package, output, root, solve):
        self.started = False
        start = perf_counter()
        result = execute_comsol(package, Path(output), Path(root), solve, get_client=self.get_client)
        return result | {"session_reused": not self.started, "native_ms": round(1000 * (perf_counter() - start))}


def serve_native(connection):
    # JVM and COMSOL diagnostics must not share MCP's protocol stdout.
    os.dup2(2, 1)
    session = NativeSession()
    with connection:
        while True:
            try:
                request = connection.recv()
            except EOFError:
                break
            if request is None:
                break
            try:
                connection.send((session.build(*request), None))
            except Exception as error:
                detail = error.detail if isinstance(error, WorkflowViolation) else {"message": str(error)}
                connection.send((None, detail))


class NativeWorker:
    def __init__(self):
        self.process = None
        self.connection = None

    def build(self, package, output, root, solve):
        if self.process is None:
            context = multiprocessing.get_context("spawn")
            self.connection, endpoint = context.Pipe()
            with endpoint:
                process = context.Process(target=serve_native, args=(endpoint,), daemon=True)
                try:
                    process.start()
                except BaseException:
                    self.connection.close()
                    self.connection = None
                    raise
                self.process = process
        try:
            self.connection.send((package, str(output), str(root), solve))
            result, error = self.connection.recv()
        except (EOFError, OSError) as failure:
            self.close()
            raise RuntimeError("COMSOL worker 已退出。冻结输入仍可用于重新构建。") from failure
        if error:
            raise WorkflowViolation(error.get("code", "NATIVE_FAILED"), error.get("field", "native"),
                                    error.get("message", "COMSOL 原生执行失败。"),
                                    **{key: value for key, value in error.items()
                                       if key not in {"code", "field", "message"}})
        return result

    def close(self):
        if self.process is None:
            return
        with self.connection:
            try:
                self.connection.send(None)
            except OSError:
                pass
        self.process.join(timeout=5)
        if self.process.is_alive():
            self.process.terminate()
            self.process.join()
        self.process.close()
        self.process = None
        self.connection = None
