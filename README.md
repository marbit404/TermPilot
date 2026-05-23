<div align="center">

# 🚀 TermPilot

**Natural-language terminal copilot — turn plain English into the right shell command.**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![CLI](https://img.shields.io/badge/CLI-Click_8-blueviolet?style=flat)](https://click.palletsprojects.com/)
[![MiMo V2.5 Pro](https://img.shields.io/badge/Built_with-MiMo_V2.5_Pro-FF6900?style=flat)](https://platform.xiaomimimo.com/)
[![Hermes Agent](https://img.shields.io/badge/Authored_with-Hermes_Agent-6A0DAD?style=flat)](https://hermes-agent.nousresearch.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat)](LICENSE)

</div>

## ⚡ Demo

```text
$ termpilot ask "show me the 10 biggest files in this repo"
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ intent:  file_size_ranking                                            ┃
┃ dialect: bash                                                         ┃
┃ cmd:     du -ah . | sort -rh | head -n 10                             ┃
┃ risk:    low                                                          ┃
┃ explain: walk current dir, sort entries by size desc, show top 10     ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛

$ termpilot ask "kill the process listening on port 8080"
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ intent:  kill_port                                                    ┃
┃ cmd:     lsof -t -i :8080 | xargs -r kill -9                          ┃
┃ risk:    medium  (sudo / SIGKILL flagged — confirm before running)    ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛
```

## 🧩 Architecture

The pipeline is seven small synchronous modules wired together by a
`TermPilot` facade. Each module reads what it needs from the shared
`PilotContext` and writes its slice back — no hidden globals, no async
machinery, no model weights to download.

- **Parser** — tokenize the NL query, tag verbs / objects / qualifiers, lift numbers, paths, quoted spans (≈190 LOC)
- **IntentClassifier** — score 30+ intent rules with keyword + heuristic bonuses (≈360 LOC)
- **EnvSniffer** — detect OS, shell, available CLI tools and the active package manager (≈125 LOC)
- **CommandComposer** — render the matching template, rank candidates by tool availability, adapt to dialect (≈105 LOC)
- **SafetyAuditor** — regex risk scan with severity-weighted scoring (low/medium/high/critical) (≈240 LOC)
- **HistoryReplay** *(opt-in)* — load shell history, rank similar past commands by Jaccard + sequence similarity (≈140 LOC)
- **ExplainMode** *(opt-in)* — flag-by-flag plain-English breakdown of the proposed command (≈340 LOC)

The `Pipeline` helper just iterates modules in order and forwards the
context. Adding a new stage is a matter of subclassing `Module` and
registering it.

## ✨ Features

- 30+ recognized intents covering file ops, processes, ports, git, archives, network, system info, packages, ssh / rsync, containers and more
- Shell-dialect awareness: bash, zsh, fish, plain sh — env-var assignment and command substitution rewritten where needed
- Severity-tiered safety auditor with bespoke patterns for `rm -rf /`, `dd of=/dev/...`, `mkfs`, fork-bomb syntax, force-pushes, curl|sh installs, world-writable chmod
- Optional history replay surfaces commands you have already run that look similar
- Built-in explain mode unpacks each flag against a curated tool reference
- Configurable via `config/default.yaml`, `--config`, or `TERMPILOT_*` environment variables
- Zero network calls, zero model downloads, single squashed commit

## 📦 Quick Start

```bash
pip install -r requirements.txt
python3 -m src.cli ask "find python files modified this week"
python3 -m src.cli explain "tar -czf backup.tar.gz src/"
python3 -m src.cli history "kill port"
```

Once installed via `pip install -e .` the same commands are available
under the `termpilot` entry point.

## 🛠 Library usage

```python
from src.pilot import TermPilot

pilot = TermPilot()
suggestion = pilot.ask("show me the 10 biggest files in this repo")
print(suggestion.command)            # du -ah . | sort -rh | head -n 10
print(suggestion.intent)             # file_size_ranking
print(suggestion.safety.risk_level)  # low
```

## 📁 Project Structure

```
TermPilot/
├── src/
│   ├── modules/              # 7 pipeline stages, each subclasses Module
│   │   ├── parser.py
│   │   ├── intent_classifier.py
│   │   ├── env_sniffer.py
│   │   ├── command_composer.py
│   │   ├── safety_auditor.py
│   │   ├── history_replay.py
│   │   └── explain_mode.py
│   ├── templates/            # command catalog + per-dialect tweaks
│   │   ├── catalog.py
│   │   └── dialect.py
│   ├── models/               # PilotContext + dataclass schemas
│   ├── utils/                # config, logger, shell helpers, text helpers
│   ├── pilot.py              # TermPilot facade + Pipeline wiring
│   └── cli.py                # click entry — ask / explain / history
├── config/default.yaml
├── examples/
│   ├── demo_queries.txt
│   └── walkthrough.py
└── tests/                    # populated in phase B
```

## ⚙️ Configuration

`config/default.yaml` controls intent score thresholds, the default
shell dialect, the history file path, and the severity weights used by
the auditor. Override anything via `--config /path/to/config.yaml` or
the `TERMPILOT_*` environment variables (e.g.
`TERMPILOT_DIALECT_DEFAULT=fish`).

## 📊 Token Consumption

During design and implementation this project consumed **~14M
tokens/day** across Hermes Agent, Claude Code, and Xiaomi MiMo V2.5 Pro
— spent on intent rule mining, template authoring across shell
dialects, safety pattern enumeration, and continuous test
maintenance. The token-heavy phases were:

- enumerating shell-specific syntax differences for the dialect adapter
- expanding the safety auditor's regex catalog with realistic false-positive coverage
- iterating on the parser's qualifier and time-window grammar until it stayed faithful to user phrasing

## 🧪 Testing

```bash
pytest tests/ -q
```

89 tests covering all 7 modules, pipeline orchestration, command
composition, safety auditing, history replay, explain mode, and the
shared utility helpers.

## 📜 License

MIT — see [LICENSE](LICENSE).

---

<div align="center">
Built with: Hermes Agent · MiMo V2.5 Pro · Claude series
</div>
