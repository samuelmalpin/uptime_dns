#!/usr/bin/env python3
import asyncio
import sys
from datetime import datetime
from collections import deque

from rich.live import Live
from rich.table import Table
from rich.panel import Panel
from rich.layout import Layout
from rich.console import Console
from rich.text import Text

import dns.resolver

console = Console()


def get_ping_command(host: str) -> str:
    if sys.platform.startswith("win"):
        return f"ping -n 1 -w 1000 {host}"
    else:
        return f"ping -c 1 -W 1 {host}"


async def async_ping(host: str) -> (bool, str):
    cmd = get_ping_command(host)
    proc = await asyncio.create_subprocess_shell(
        cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=4)
    except asyncio.TimeoutError:
        try:
            proc.kill()
        except Exception:
            pass
        return False, "timeout"

    out = stdout.decode(errors="ignore") + stderr.decode(errors="ignore")
    ok = proc.returncode == 0
    return ok, out.strip()


def dns_lookup_sync(name: str, server: str):
    resolver = dns.resolver.Resolver()
    resolver.nameservers = [server]
    resolver.timeout = 2
    resolver.lifetime = 3
    try:
        ans = resolver.resolve(name, "A")
        return True, ", ".join([r.to_text() for r in ans])
    except Exception as e:
        return False, str(e)


async def async_dns_lookup(name: str, server: str) -> (bool, str):
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, dns_lookup_sync, name, server)


def render_panel(statuses, logs):
    tests_table = Table(title="Checks", expand=True)
    tests_table.add_column("Test")
    tests_table.add_column("Status")
    tests_table.add_column("Detail")
    for k, v in statuses.items():
        state = v.get("ok")
        ts = v.get("time")
        detail = v.get("detail")
        txt = Text("OK", style="bold green") if state else Text("FAIL", style="bold red")
        tests_table.add_row(k, txt, f"{detail} ({ts})")

    log_panel = Panel("\n".join(logs) or "-", title="Log (latest)")
    layout = Layout()
    layout.split_row(Layout(tests_table, name="left"), Layout(log_panel, name="right"))
    return layout


async def monitor(dns_ip: str, record: str, interval: int = 5):
    statuses = {
        "Ping DNS": {"ok": False, "detail": "-", "time": "-"},
        "Resolve Record": {"ok": False, "detail": "-", "time": "-"},
        "Ping perdu.com": {"ok": False, "detail": "-", "time": "-"},
    }
    logs = deque(maxlen=20)

    if sys.platform.startswith("win"):
        try:
            asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
        except Exception:
            pass

    with Live(render_panel(statuses, logs), refresh_per_second=4, console=console) as live:
        while True:
            t = datetime.now().strftime("%H:%M:%S")
            ping_task = asyncio.create_task(async_ping(dns_ip))
            dns_task = asyncio.create_task(async_dns_lookup(record, dns_ip))
            ping_ext_task = asyncio.create_task(async_ping("perdu.com"))

            results = await asyncio.gather(ping_task, dns_task, ping_ext_task)

            ok1, out1 = results[0]
            ok2, out2 = results[1]
            ok3, out3 = results[2]

            statuses["Ping DNS"] = {"ok": ok1, "detail": (out1.splitlines()[0] if isinstance(out1, str) and out1 else str(out1)), "time": t}
            statuses["Resolve Record"] = {"ok": ok2, "detail": str(out2), "time": t}
            statuses["Ping perdu.com"] = {"ok": ok3, "detail": (out3.splitlines()[0] if isinstance(out3, str) and out3 else str(out3)), "time": t}

            logs.appendleft(f"[{t}] DNS ping: {'OK' if ok1 else 'FAIL'} | Resolve: {'OK' if ok2 else 'FAIL'} | perdu.com: {'OK' if ok3 else 'FAIL'}")

            # update live display
            live.update(render_panel(statuses, logs))

            await asyncio.sleep(interval)


def main():
    console.print("Bienvenue — simple monitor DNS (CLI semi-graphique)")
    dns_ip = console.input("IP du DNS à tester: ")
    record = console.input("Nom à résoudre (ex: server.local): ")
    interval = 5
    try:
        asyncio.run(monitor(dns_ip.strip(), record.strip(), interval=interval))
    except KeyboardInterrupt:
        console.print("\nArrêt demandé — au revoir.")


if __name__ == "__main__":
    main()
