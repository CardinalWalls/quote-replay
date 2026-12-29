"""Offline contract check against the upstream DataFlow-Agent sandbox base.

Pass a local checkout at the revision given in README.md. Only the upstream
stdlib interface is needed. No model, installed DataFlow or network required.
"""
import argparse
import copy
import hashlib
import importlib.util
from pathlib import Path
import sys

import quote_lab as lab

COMMIT = "137ded4fd3dae5eed50fa54b64991c13c677b3e3"
BASE_SHA256 = "c1d30ca08faf85537304ba5a468d6dc9f336f466c840b49920c02691e33c1475"


def load_contract(checkout):
    path = checkout / "dataflow_agent/sandbox/base.py"
    if hashlib.sha256(path.read_bytes()).hexdigest() != BASE_SHA256:
        raise ValueError("Use OpenDCAI/DataFlow-Agent at " + COMMIT)
    spec = importlib.util.spec_from_file_location("quote_sandbox_contract", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def make_client(api, arrival):
    class Procurement(api.SandboxClientABC):
        stateful = True

        def __init__(self):
            self.fixture = lab.standard()
            self.sessions = {}

        def list_tools(self, domain=None):
            descriptions = ["读任务说明", "读当前销售清单", "查当前分工", "查本期新回信"]
            tools = [api.ToolSchema(name, description)
                     for name, description in zip(lab.TOOLS[:-1], descriptions)]
            tools.append(api.ToolSchema("submit", "递交本期核价表，进入下一期", [
                {"name": "rows", "type": "array", "required": True}]))
            return tools

        def create_session(self, domain, *, worker_id=None, config=None):
            worker = worker_id or self.new_worker_id()
            if worker in self.sessions:
                raise ValueError("Session already active")
            self.sessions[worker] = lab.new_run(arrival, worker)
            return worker

        def destroy_session(self, domain, *, worker_id=None):
            self.sessions.pop(worker_id, None)

        def execute(self, action, params=None, *, worker_id=None, timeout=None):
            if worker_id not in self.sessions:
                return api.ToolResult(ok=False, error="Inactive session")
            args = {} if params is None else params
            expected = {"rows"} if action == "submit" else set()
            if not isinstance(args, dict) or set(args) != expected:
                return api.ToolResult(ok=False, error="Invalid tool arguments")
            try:
                item = lab.call(self.fixture, self.sessions[worker_id], action,
                                copy.deepcopy(args.get("rows")))
            except ValueError as exc:
                return api.ToolResult(ok=False, error=str(exc))
            end = action == "submit" and item["round"] == 3
            return api.ToolResult(ok=True, observation=copy.deepcopy(item), is_final=end)

        def close(self):
            self.sessions.clear()

    return Procurement()


def check(checkout):
    api = load_contract(checkout)
    archive = lab.read(lab.HERE / "两次实跑.json")
    checks = []
    for trial in archive["trials"]:
        trace = trial["trace"]
        with make_client(api, trace["q4_round"]) as client:
            worker = client.create_session("procurement", worker_id=trace["operator"])
            spare = client.create_session("procurement")
            if [t.name for t in client.list_tools()] != list(lab.TOOLS):
                raise ValueError("Tool list changed")
            events = trace["events"]
            for index, event in enumerate(events):
                args = {} if event["input"] is None else {"rows": event["input"]}
                result = client.execute(event["tool"], args, worker_id=worker)
                if not result.ok or result.observation != event["output"]:
                    raise ValueError(f"Observation mismatch at step {index+1}")
                if result.is_final != (index == len(events)-1):
                    raise ValueError("Unexpected episode boundary")
            if lab.replay(client.fixture, client.sessions[worker]) != trial["score"]:
                raise ValueError("Score mismatch")
            if client.sessions[spare]["events"]:
                raise ValueError("Cross-session state")
            client.destroy_session("procurement", worker_id=worker)
            if client.execute("brief", worker_id=worker).ok:
                raise ValueError("Closed session accepted a call")
            client.create_session("procurement", worker_id=worker)
            if client.sessions[worker]["events"]:
                raise ValueError("Session did not reset")
            checks.append(len(events))
    print(f"Replayed {len(checks)} traces, {sum(checks)} observations matched. "
          "Scores, termination and session reset verified.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    check(parser.parse_args().checkout)
