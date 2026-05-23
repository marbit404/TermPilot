"""TermPilot CLI — `termpilot ask`, `termpilot explain`, `termpilot history`."""

from __future__ import annotations

import json
import sys
from typing import Any

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from src.pilot import TermPilot
from src.utils.colors import severity_color


_console = Console()


def _print_suggestion(suggestion: Any) -> None:
    safety = suggestion.safety
    risk_color = severity_color(safety.risk_level)
    body = Text()
    body.append("intent:  ", style="bold")
    body.append(f"{suggestion.intent}\n", style="cyan")
    body.append("dialect: ", style="bold")
    body.append(f"{suggestion.dialect}\n", style="magenta")
    body.append("cmd:     ", style="bold")
    body.append(f"{suggestion.command}\n", style="bold green")
    body.append("risk:    ", style="bold")
    body.append(f"{safety.risk_level} (score={safety.score})\n", style=risk_color)
    if suggestion.explanation:
        body.append("explain: ", style="bold")
        body.append(f"{suggestion.explanation}\n", style="white")
    if suggestion.alternatives:
        body.append("alt:     ", style="bold")
        body.append("\n         ".join(suggestion.alternatives) + "\n", style="dim")
    if safety.warnings:
        body.append("warn:    ", style="bold yellow")
        body.append("\n         ".join(safety.warnings) + "\n", style="yellow")
    if suggestion.history_matches:
        body.append("history: ", style="bold")
        for hm in suggestion.history_matches:
            body.append(f"\n         [{hm.similarity:.2f}] {hm.command}", style="dim")
        body.append("\n")

    panel = Panel(
        body,
        title=f"[bold]TermPilot[/bold] · {suggestion.confidence} confidence",
        border_style=risk_color,
    )
    _console.print(panel)


@click.group(help="Natural-language terminal copilot.")
@click.option("--config", "config_path", default=None, help="Path to YAML config.")
@click.pass_context
def cli(ctx: click.Context, config_path: str | None) -> None:
    ctx.ensure_object(dict)
    ctx.obj["pilot"] = TermPilot(config_path)


@cli.command("ask", help="Translate a natural-language query into a shell command.")
@click.argument("query", nargs=-1, required=True)
@click.option("--history/--no-history", default=False, help="Include similar past commands.")
@click.option("--explain/--no-explain", default=True, help="Attach plain-English explanation.")
@click.option("--dialect", type=click.Choice(["bash", "zsh", "fish", "sh"]), default=None)
@click.option("--json", "as_json", is_flag=True, help="Emit JSON instead of rich panel.")
@click.pass_context
def ask_cmd(ctx: click.Context, query, history: bool, explain: bool, dialect: str | None, as_json: bool) -> None:
    pilot: TermPilot = ctx.obj["pilot"]
    text = " ".join(query).strip()
    if not text:
        click.echo("error: empty query", err=True)
        sys.exit(2)

    suggestion = pilot.ask(text, history=history, explain=explain, dialect=dialect)

    if as_json:
        click.echo(json.dumps(suggestion.to_dict(), indent=2))
        return

    _print_suggestion(suggestion)
    if suggestion.safety.requires_confirm:
        _console.print(
            f"[bold {severity_color(suggestion.safety.risk_level)}]"
            "⚠  This command needs manual review before running.[/]"
        )


@cli.command("explain", help="Explain an existing shell command.")
@click.argument("command", nargs=-1, required=True)
@click.pass_context
def explain_cmd(ctx: click.Context, command) -> None:
    pilot: TermPilot = ctx.obj["pilot"]
    text = " ".join(command).strip()
    if not text:
        click.echo("error: empty command", err=True)
        sys.exit(2)

    block = pilot.explain(text)
    table = Table(title=f"explain: {block.command}", show_lines=False)
    table.add_column("kind", style="bold")
    table.add_column("token / flag", style="cyan")
    table.add_column("meaning")

    for part in block.parts:
        table.add_row(part.get("tool", ""), part.get("args", ""), part.get("summary", ""))

    if block.summary:
        _console.print(Panel(block.summary, title="summary", border_style="green"))
    _console.print(table)
    if block.notes:
        for note in block.notes:
            _console.print(f"[dim]note: {note}[/dim]")


@cli.command("history", help="Search shell history for similar past commands.")
@click.argument("query", nargs=-1, required=True)
@click.option("--last", default=20, show_default=True, help="Max matches to show.")
@click.pass_context
def history_cmd(ctx: click.Context, query, last: int) -> None:
    pilot: TermPilot = ctx.obj["pilot"]
    text = " ".join(query).strip()
    matches = pilot.replay(text)
    if not matches:
        _console.print("[dim]no matches[/dim]")
        return

    table = Table(title=f"history matches for: {text}")
    table.add_column("similarity", style="cyan")
    table.add_column("command")
    for match in matches[:last]:
        table.add_row(f"{match.similarity:.2f}", match.command)
    _console.print(table)


def main() -> None:
    cli(obj={})


if __name__ == "__main__":
    main()
