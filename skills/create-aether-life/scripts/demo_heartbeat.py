"""Replay a fictional six-layer instance using the real instance and heartbeat storage."""
import argparse
import datetime
import subprocess
import sys
import tempfile
from pathlib import Path

from heartbeat_runtime import log_heartbeat, read_heartbeat_log


def replay(parent):
    name = "Orchard"
    subprocess.run([sys.executable, str(Path(__file__).with_name("create_instance.py")),
                    name, "--project", "Orange Observatory", "--path", str(parent)], check=True)
    instance = parent / name
    events = [
        ("09:00", "ok", "感知", "收到观察任务：记录果园的晨间光照。"),
        ("09:15", "ok", "记忆", "把第一份观察写入当天的记录。"),
        ("09:30", "skipped", "行为", "进入休息时段，本轮跳过观察。"),
    ]
    for clock, status, layer, note in events:
        now = datetime.datetime.fromisoformat("2026-01-01T" + clock + ":00+08:00")
        log_heartbeat(instance, status, {"layer": layer, "note": note}, now=now)
    print("示例心跳回放 · 以下为预设事件")
    for event in read_heartbeat_log(instance):
        details = event["details"]
        print(event["timestamp"], event["status"], details["layer"], details["note"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, help="Keep the generated Orchard instance in this directory")
    args = parser.parse_args()
    if args.output:
        replay(args.output)
    else:
        with tempfile.TemporaryDirectory() as folder:
            replay(Path(folder))
