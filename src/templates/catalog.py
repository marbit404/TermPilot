"""Command template catalog — one (or more) templates per intent.

Each template is a Python callable that takes the parsed query and the
detected env snapshot, and returns a list of candidate command strings.
The first element is the preferred command; subsequent entries are
alternatives that the composer can surface to the user.

All templates produce *POSIX-flavored* commands; dialect adaptation
happens later in :pyfunc:`src.templates.dialect.adapt`.
"""

from __future__ import annotations

from typing import Callable

from src.models.schemas import EnvSnapshot, ParsedQuery
from src.utils.shell import shell_quote


Template = Callable[[ParsedQuery, EnvSnapshot], list[str]]


# ----------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------
def _glob_or_ext(parsed: ParsedQuery, default: str = "*") -> str:
    globs = parsed.flags.get("globs") or []
    if globs:
        return globs[0]
    exts = parsed.flags.get("extensions") or []
    if exts:
        return f"*{exts[0]}"
    return default


def _path_or_dot(parsed: ParsedQuery) -> str:
    if parsed.paths:
        return shell_quote(parsed.paths[0])
    return "."


def _limit(parsed: ParsedQuery, default: int = 10) -> int:
    val = parsed.flags.get("limit", default)
    try:
        return max(1, int(val))
    except (TypeError, ValueError):
        return default


def _time_window_minutes(parsed: ParsedQuery, default: int = 60 * 24 * 7) -> int:
    unit = parsed.flags.get("time_unit")
    amount = parsed.flags.get("time_amount", 1)
    try:
        amount = int(amount)
    except (TypeError, ValueError):
        amount = 1
    multipliers = {
        "second": 1 / 60,
        "minute": 1,
        "hour": 60,
        "day": 60 * 24,
        "week": 60 * 24 * 7,
        "month": 60 * 24 * 30,
        "year": 60 * 24 * 365,
    }
    if unit in multipliers:
        return max(1, int(multipliers[unit] * amount))
    if "time_window" in parsed.flags:
        return 60 * 24  # default to one day when only fuzzy "today" was given
    return default


def _time_window_minutes_arg(parsed: ParsedQuery) -> str:
    """Return a ``find -mmin -N`` argument."""
    return f"-{_time_window_minutes(parsed)}"


def _quoted_pattern(parsed: ParsedQuery, fallback: str = "TODO") -> str:
    if parsed.quoted:
        return shell_quote(parsed.quoted[0])
    # Pull last token longer than 2 chars as a pattern guess.
    for tok in reversed(parsed.tokens):
        if len(tok) > 2 and tok not in {"file", "files", "lines", "line", "log"}:
            return shell_quote(tok)
    return shell_quote(fallback)


# ----------------------------------------------------------------------
# Templates per intent
# ----------------------------------------------------------------------
def _file_search(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    glob = _glob_or_ext(p, "*")
    base = _path_or_dot(p)
    out = [f"find {base} -type f -name {shell_quote(glob)}"]
    if env.has_tool("fd"):
        out.append(f"fd --type f {shell_quote(glob.lstrip('*'))} {base}")
    return out


def _file_size_ranking(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    base = _path_or_dot(p)
    n = _limit(p, 10)
    primary = f"du -ah {base} | sort -rh | head -n {n}"
    alts = [f"find {base} -type f -printf '%s %p\\n' 2>/dev/null | sort -rn | head -n {n}"]
    return [primary, *alts]


def _file_recent(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    base = _path_or_dot(p)
    glob = _glob_or_ext(p, "*")
    mmin = _time_window_minutes_arg(p)
    cmd = f"find {base} -type f -name {shell_quote(glob)} -mmin {mmin}"
    return [cmd]


def _grep_text(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    pattern = _quoted_pattern(p)
    base = _path_or_dot(p)
    primary = f"grep -RIn {pattern} {base}"
    if env.has_tool("rg"):
        return [f"rg -n {pattern} {base}", primary]
    return [primary]


def _extract_emails(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    target = shell_quote(p.paths[0]) if p.paths else "input.txt"
    pattern = r"'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}'"
    return [f"grep -EhoI {pattern} {target} | sort -u"]


def _extract_urls(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    target = shell_quote(p.paths[0]) if p.paths else "input.txt"
    pattern = r"'https?://[^[:space:]]+'"
    return [f"grep -EhoI {pattern} {target} | sort -u"]


def _extract_ips(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    target = shell_quote(p.paths[0]) if p.paths else "input.txt"
    pattern = r"'\b([0-9]{1,3}\.){3}[0-9]{1,3}\b'"
    return [f"grep -EhoI {pattern} {target} | sort -u"]


def _process_list(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    if "ps" in env.available_tools:
        return ["ps -eo pid,user,%cpu,%mem,cmd --sort=-%cpu | head -n 20"]
    return ["top -b -n 1 | head -n 25"]


def _process_kill(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    pid = p.flags.get("pid")
    if pid:
        return [f"kill {int(pid)}", f"kill -9 {int(pid)}"]
    needle = _quoted_pattern(p, fallback="myproc")
    return [f"pkill -f {needle}"]


def _kill_port(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    port = int(p.flags.get("port", 8080))
    if env.has_tool("lsof"):
        return [
            f"lsof -t -i :{port} | xargs -r kill -9",
            f"fuser -k {port}/tcp",
        ]
    return [f"fuser -k {port}/tcp"]


def _port_listen(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    if env.has_tool("ss"):
        return ["ss -tulpn"]
    if env.has_tool("netstat"):
        return ["netstat -tulpn"]
    return ["lsof -i -P -n | grep LISTEN"]


def _git_status(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    return ["git status --short --branch"]


def _git_log(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    n = _limit(p, 20)
    return [
        f"git log --oneline --graph --decorate -n {n}",
        f"git log --pretty=format:'%h %ad %s' --date=short -n {n}",
    ]


def _git_diff(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    return ["git diff --stat", "git diff"]


def _git_branch(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    return ["git branch -vv", "git branch -a"]


def _archive_create(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    target = shell_quote(p.paths[0]) if p.paths else "src"
    return [
        f"tar -czf backup.tar.gz {target}",
        f"zip -r backup.zip {target}",
    ]


def _archive_extract(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    target = shell_quote(p.paths[0]) if p.paths else "archive.tar.gz"
    return [f"tar -xzf {target}", f"unzip {target}"]


def _network_ping(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    host = shell_quote(p.paths[0]) if p.paths else (
        shell_quote(p.quoted[0]) if p.quoted else "example.com"
    )
    return [f"ping -c 4 {host}"]


def _network_download(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    url = shell_quote(p.paths[0]) if p.paths else (
        shell_quote(p.quoted[0]) if p.quoted else "https://example.com/file"
    )
    cmds: list[str] = []
    if env.has_tool("curl"):
        cmds.append(f"curl -fLO {url}")
    if env.has_tool("wget"):
        cmds.append(f"wget {url}")
    if not cmds:
        cmds.append(f"curl -fLO {url}")
    return cmds


def _system_info(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    return ["uname -a", "cat /etc/os-release"]


def _disk_usage(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    return ["df -h", "du -sh ./*"]


def _memory_usage(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    if env.has_tool("free"):
        return ["free -h"]
    return ["vm_stat"]


def _package_install(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    name = _quoted_pattern(p, fallback="package")
    pm = env.package_manager or "apt-get"
    if pm == "brew":
        return [f"brew install {name}"]
    if pm in {"apt", "apt-get"}:
        return [f"sudo apt-get update && sudo apt-get install -y {name}"]
    if pm == "dnf":
        return [f"sudo dnf install -y {name}"]
    if pm == "yum":
        return [f"sudo yum install -y {name}"]
    if pm == "pacman":
        return [f"sudo pacman -S --noconfirm {name}"]
    if pm == "apk":
        return [f"sudo apk add {name}"]
    return [f"sudo apt-get install -y {name}"]


def _package_uninstall(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    name = _quoted_pattern(p, fallback="package")
    pm = env.package_manager or "apt-get"
    if pm == "brew":
        return [f"brew uninstall {name}"]
    if pm in {"apt", "apt-get"}:
        return [f"sudo apt-get remove -y {name}"]
    if pm == "dnf":
        return [f"sudo dnf remove -y {name}"]
    if pm == "pacman":
        return [f"sudo pacman -R --noconfirm {name}"]
    return [f"sudo apt-get remove -y {name}"]


def _permissions(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    target = shell_quote(p.paths[0]) if p.paths else "."
    return [f"chmod -R 644 {target}", f"chmod +x {target}"]


def _ssh_connect(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    host = shell_quote(p.paths[0]) if p.paths else (
        shell_quote(p.quoted[0]) if p.quoted else "user@host"
    )
    return [f"ssh {host}"]


def _rsync_copy(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    src = shell_quote(p.paths[0]) if p.paths else "src/"
    dst = shell_quote(p.paths[1]) if len(p.paths) > 1 else "user@host:/dst/"
    return [f"rsync -avz --progress {src} {dst}"]


def _count_lines(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    target = shell_quote(p.paths[0]) if p.paths else "*"
    return [f"wc -l {target}"]


def _sort_unique(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    target = shell_quote(p.paths[0]) if p.paths else "input.txt"
    return [f"sort -u {target}", f"sort {target} | uniq"]


def _tail_log(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    target = shell_quote(p.paths[0]) if p.paths else "/var/log/syslog"
    n = _limit(p, 100)
    return [f"tail -n {n} -f {target}"]


def _docker_ps(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    return ["docker ps", "docker ps -a"]


def _kubectl_pods(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    return ["kubectl get pods -A", "kubectl get pods"]


def _generic(p: ParsedQuery, env: EnvSnapshot) -> list[str]:
    # Last-resort fallback. Echo the query so the user can hand-edit.
    return [f"echo {shell_quote(p.raw)}"]


# ----------------------------------------------------------------------
# Catalog
# ----------------------------------------------------------------------
CATALOG: dict[str, Template] = {
    "file_search": _file_search,
    "file_size_ranking": _file_size_ranking,
    "file_recent": _file_recent,
    "grep_text": _grep_text,
    "extract_emails": _extract_emails,
    "extract_urls": _extract_urls,
    "extract_ips": _extract_ips,
    "process_list": _process_list,
    "process_kill": _process_kill,
    "kill_port": _kill_port,
    "port_listen": _port_listen,
    "git_status": _git_status,
    "git_log": _git_log,
    "git_diff": _git_diff,
    "git_branch": _git_branch,
    "archive_create": _archive_create,
    "archive_extract": _archive_extract,
    "network_ping": _network_ping,
    "network_download": _network_download,
    "system_info": _system_info,
    "disk_usage": _disk_usage,
    "memory_usage": _memory_usage,
    "package_install": _package_install,
    "package_uninstall": _package_uninstall,
    "permissions": _permissions,
    "ssh_connect": _ssh_connect,
    "rsync_copy": _rsync_copy,
    "count_lines": _count_lines,
    "sort_unique": _sort_unique,
    "tail_log": _tail_log,
    "docker_ps": _docker_ps,
    "kubectl_pods": _kubectl_pods,
    "generic_shell": _generic,
}


def render(intent: str, parsed: ParsedQuery, env: EnvSnapshot) -> list[str]:
    """Render the template for *intent* against *parsed* / *env*."""
    template = CATALOG.get(intent, _generic)
    try:
        return template(parsed, env) or [_generic(parsed, env)[0]]
    except Exception:  # pragma: no cover - defensive
        return _generic(parsed, env)
