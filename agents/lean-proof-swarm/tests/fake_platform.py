"""A local stand-in for the platform's swarm file protocol, for tests only.

It implements what agents/shared/platform_swarm.py reads and writes: spawn/cancel requests in
AGENT_SWARM_REQUESTS, a status file at AGENT_SWARM_STATUS, per-child status in AGENT_SWARM_CHILDREN/<id>.json
(with "delivered" once results are in place) and AGENT_SWARM_RESULTS/<id>/{output/, run.log, result.json}.
Each child runs as a local subprocess in its agent folder with the platform's environment variables.
``reject_astra=True`` rejects astra-tier spawns, to exercise the fallback to sol. ``reject(request) -> reason or
None`` rejects any other spawn request (for example an unapproved account, or a field an older platform lacks).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

AGENTS = Path(__file__).resolve().parents[2]


class FakePlatform:
    def __init__(self, root: Path, agent: str = "lean-proof-swarm", max_children: int = 20, reject_astra=False,
                 extra_env: dict | None = None, reject=None):
        self.root, self.agent, self.max_children = Path(root), agent, max_children
        self.reject_astra, self.extra_env, self.reject = reject_astra, extra_env or {}, reject
        self.req = self.root / "requests"
        self.chi = self.root / "children"
        self.res = self.root / "results"
        for d in (self.req, self.chi, self.res):
            d.mkdir(parents=True, exist_ok=True)
        self.status_path = self.root / "status.json"
        self.ids: list[str] = []
        self.errors: list[dict] = []
        self.procs: dict[str, subprocess.Popen] = {}
        self.logs: dict = {}
        self.queue: list[dict] = []
        self.spawn_log: list[dict] = []
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._write_status()

    def env(self) -> dict:
        return {"AGENT_SWARM_REQUESTS": str(self.req), "AGENT_SWARM_STATUS": str(self.status_path),
                "AGENT_SWARM_CHILDREN": str(self.chi), "AGENT_SWARM_RESULTS": str(self.res)}

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._thread.join(timeout=10)
        for p in self.procs.values():
            if p.poll() is None:
                p.kill()
                p.wait()
        for fh in self.logs.values():
            fh.close()

    def _write_status(self):
        tmp = self.status_path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"children": self.ids, "errors": self.errors, "counts": {"total": len(self.ids)},
                                   "servers": [{"id": "local", "label": "local"}], "connections": []}), encoding="utf-8")
        os.replace(tmp, self.status_path)

    def _child_status(self, cid: str, status: str, delivered: bool = False):
        tmp = self.chi / f".{cid}.tmp"
        tmp.write_text(json.dumps({"id": cid, "status": status, "delivered": delivered, "server": "local"}),
                       encoding="utf-8")
        os.replace(tmp, self.chi / f"{cid}.json")

    def _loop(self):
        while not self._stop.is_set():
            for f in sorted(self.req.glob("*.json")):
                try:
                    r = json.loads(f.read_text(encoding="utf-8"))
                except ValueError:
                    continue
                f.unlink()
                if r.get("action") == "spawn":
                    self.spawn_log.append(r)
                    why = self.reject(r) if self.reject else None
                    if self.reject_astra and r.get("tier") == "astra":
                        self.errors.append({"id": r["id"], "error": "no approved astra account"})
                    elif why:
                        self.errors.append({"id": r["id"], "error": why})
                    else:
                        self.ids.append(r["id"])
                        self._child_status(r["id"], "queued")
                        self.queue.append(r)
                    self._write_status()
                elif r.get("action") == "cancel":
                    for cid, p in self.procs.items():
                        if (r["id"] in ("*", cid)) and p.poll() is None:
                            p.kill()
                    self.queue = [q for q in self.queue if r["id"] not in ("*", q["id"])]
            running = [c for c, p in self.procs.items() if p.poll() is None]
            while self.queue and len(running) < self.max_children:
                self._start(self.queue.pop(0))
                running = [c for c, p in self.procs.items() if p.poll() is None]
            for cid, p in list(self.procs.items()):
                if p.poll() is not None and not (self.chi / f"{cid}.json").read_text().count('"delivered": true'):
                    self.logs.pop(cid).close()
                    status = "succeeded" if p.returncode == 0 else "failed"
                    (self.res / cid / "result.json").write_text(json.dumps({"status": status}), encoding="utf-8")
                    self._child_status(cid, status, delivered=True)
            time.sleep(0.2)

    def _start(self, r: dict):
        cid = r["id"]
        base = self.res / cid
        (base / "output").mkdir(parents=True, exist_ok=True)
        files = None
        if r.get("files"):
            files = base / "parent-files"
            shutil.copytree(r["files"], files)
        inp = base / "inputs.json"
        inp.write_text(json.dumps(r.get("inputs") or {}), encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if not k.startswith("AGENT_SWARM")}
        env.update(self.extra_env)
        env.update({"AGENT_INPUT_PATH": str(inp), "AGENT_OUTPUT_DIR": str(base / "output"),
                    "AGENT_SWARM_CHILD_ID": cid, "AGENT_PARENT_RUN_ID": "local-parent",
                    "AGENT_PLAN_TIER": r.get("tier") or ""})
        if files:
            env["AGENT_PARENT_FILES_DIR"] = str(files)
        cmd = list(r.get("command") or ["python", "run.py"])
        if cmd[0] == "python":
            cmd[0] = sys.executable
        log = self.logs[cid] = open(base / "run.log", "w", encoding="utf-8")
        self.procs[cid] = subprocess.Popen(cmd, cwd=AGENTS / (r.get("agent") or self.agent), env=env, stdout=log,
                                           stderr=subprocess.STDOUT)
        self._child_status(cid, "running")
