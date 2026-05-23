"""Walkthrough — runs the demo queries and prints suggestions.

Usage:
    python3 -m examples.walkthrough
"""

from __future__ import annotations

from pathlib import Path

from src.pilot import TermPilot


def main() -> None:
    queries_file = Path(__file__).with_name("demo_queries.txt")
    queries = [line.strip() for line in queries_file.read_text().splitlines() if line.strip()]

    pilot = TermPilot()
    for q in queries:
        suggestion = pilot.ask(q)
        print(f"Q: {q}")
        print(f"  cmd:    {suggestion.command}")
        print(f"  intent: {suggestion.intent}")
        print(f"  risk:   {suggestion.safety.risk_level}")
        print()


if __name__ == "__main__":
    main()
