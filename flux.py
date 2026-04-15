# flux-log: 捕捉你的流动瞬间，记录正在做什么、感觉如何、流动强度
# 单文件 CLI，数据存在 ~/.flux_log/records.json

import json
import sys
import re
from datetime import datetime, timedelta
from pathlib import Path

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text

# 数据目录和文件路径
DATA_DIR = Path.home() / ".flux_log"
RECORDS_FILE = DATA_DIR / "records.json"

console = Console()


def ensure_data_dir():
    DATA_DIR.mkdir(exist_ok=True)
    if not RECORDS_FILE.exists():
        RECORDS_FILE.write_text("[]", encoding="utf-8")


def load_records() -> list[dict]:
    return json.loads(RECORDS_FILE.read_text(encoding="utf-8"))


def save_records(records: list[dict]):
    RECORDS_FILE.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")


def stars(intensity: int) -> str:
    return "★" * intensity + "☆" * (5 - intensity)


def cmd_add():
    console.print("[dim]─────────────────────────[/dim]")
    activity = console.input("[cyan]正在做什么？[/cyan] ").strip()
    if not activity:
        console.print("[dim]已取消。[/dim]")
        return

    feeling = console.input("[cyan]感觉如何？[/cyan] ").strip()
    if not feeling:
        console.print("[dim]已取消。[/dim]")
        return

    raw = console.input("[cyan]流动强度 1-5？[/cyan] [dim](默认 3)[/dim] ").strip()
    try:
        intensity = int(raw) if raw else 3
        intensity = max(1, min(5, intensity))
    except ValueError:
        intensity = 3

    now = datetime.now()
    record = {
        "id": now.strftime("%Y%m%d_%H%M%S"),
        "ts": now.isoformat(),
        "activity": activity,
        "feeling": feeling,
        "intensity": intensity,
    }

    records = load_records()
    records.append(record)
    save_records(records)

    time_str = now.strftime("%H:%M")
    console.print(f"\n[green]✦[/green] [bold]{time_str}[/bold] 已钉住 · [cyan]{activity}[/cyan] · 强度 [yellow]{stars(intensity)}[/yellow]")


def render_records_table(day_records: list[dict]) -> Table:
    table = Table(show_header=True, header_style="bold dim", box=None, padding=(0, 1))
    table.add_column("时间", style="dim", width=6)
    table.add_column("活动", style="cyan")
    table.add_column("感受", style="default")
    table.add_column("强度", style="yellow")

    for r in day_records:
        t = datetime.fromisoformat(r["ts"]).strftime("%H:%M")
        table.add_row(t, r["activity"], r["feeling"], stars(r["intensity"]))

    return table


def cmd_today():
    records = load_records()
    today_str = datetime.now().strftime("%Y%m%d")
    today_records = [r for r in records if r["id"].startswith(today_str)]

    if not today_records:
        console.print("[dim]今天还没有流动瞬间，去做点什么吧。[/dim]")
        return

    avg = sum(r["intensity"] for r in today_records) / len(today_records)
    title = f"今天  ·  {len(today_records)} 个流动瞬间  ·  平均强度 {avg:.1f}"

    table = render_records_table(today_records)
    console.print(Panel(table, title=title, border_style="cyan", padding=(0, 1)))


def tokenize(text: str) -> list[str]:
    # 按空格和常见标点切分，过滤掉 2 字以下的词
    tokens = re.split(r"[\s，。！？、：；\u201c\u201d\u2018\u2019「」【】()\[\]]+", text)
    return [t for t in tokens if len(t) > 2]


def cmd_heatmap():
    records = load_records()
    if not records:
        console.print("[dim]还没有任何记录。[/dim]")
        return

    # 统计词频
    freq: dict[str, int] = {}
    for r in records:
        for word in tokenize(r["activity"]):
            freq[word] = freq.get(word, 0) + 1

    if not freq:
        console.print("[dim]活动词过短，无法生成热图。[/dim]")
        return

    top = sorted(freq.items(), key=lambda x: x[1], reverse=True)[:15]
    max_count = top[0][1]
    bar_max = 20

    console.print()
    console.print("[bold cyan]什么活动最容易让你进入流动？[/bold cyan]")
    console.print("[dim]─────────────────────────────────────[/dim]")

    for word, count in top:
        filled = round(count / max_count * bar_max)
        empty = bar_max - filled
        bar = "█" * filled + "░" * empty
        # 高频用亮色，低频用暗色
        ratio = count / max_count
        style = "bright_cyan" if ratio > 0.6 else ("cyan" if ratio > 0.3 else "dim")
        label = f"{word:<8}"
        console.print(f"  [bold]{label}[/bold]  [{style}]{bar}[/{style}]  [dim]{count}次[/dim]")

    console.print()


def cmd_log(days: int = 7):
    records = load_records()
    cutoff = datetime.now() - timedelta(days=days)

    recent = [r for r in records if datetime.fromisoformat(r["ts"]) >= cutoff]
    if not recent:
        console.print(f"[dim]最近 {days} 天没有任何记录。[/dim]")
        return

    # 按日期分组
    groups: dict[str, list[dict]] = {}
    for r in recent:
        day = datetime.fromisoformat(r["ts"]).strftime("%Y-%m-%d")
        groups.setdefault(day, []).append(r)

    for day in sorted(groups.keys(), reverse=True):
        day_records = groups[day]
        avg = sum(r["intensity"] for r in day_records) / len(day_records)

        # 今天特别标注
        label = day
        if day == datetime.now().strftime("%Y-%m-%d"):
            label += "  [dim]今天[/dim]"

        title = f"{label}  ·  {len(day_records)} 条  ·  均强度 {avg:.1f}"
        table = render_records_table(day_records)
        console.print(Panel(table, title=title, border_style="dim", padding=(0, 1)))


def print_help():
    console.print("[bold cyan]flux-log[/bold cyan]  捕捉你的流动瞬间\n")
    console.print("  [cyan]add[/cyan]            记录一个流动瞬间")
    console.print("  [cyan]today[/cyan]          查看今天的时间轴")
    console.print("  [cyan]heatmap[/cyan]        活动词频热图")
    console.print("  [cyan]log[/cyan] [--days N]  最近 N 天记录（默认 7）\n")


if __name__ == "__main__":
    ensure_data_dir()

    args = sys.argv[1:]
    if not args:
        print_help()
        sys.exit(0)

    cmd = args[0]

    if cmd == "add":
        cmd_add()
    elif cmd == "today":
        cmd_today()
    elif cmd == "heatmap":
        cmd_heatmap()
    elif cmd == "log":
        days = 7
        if "--days" in args:
            idx = args.index("--days")
            try:
                days = int(args[idx + 1])
            except (IndexError, ValueError):
                pass
        cmd_log(days)
    else:
        print_help()
