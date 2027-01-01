from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import hashlib
import json
import os
import re
import subprocess
import sys
from typing import Iterable, Iterator

# CI runners default stdout to a legacy codepage; audit output is Chinese.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parents[1]
# self_test.py sets CBIO_ROOT to redirect all checks at a synthetic fixture tree.
_override = os.environ.get("CBIO_ROOT")
if _override:
    ROOT = Path(_override).expanduser().resolve()
SOURCE_ROOTS = (ROOT / "src" / "shared", ROOT / "src" / "full_only")
TEXT_SUFFIXES = {".txt", ".yml", ".mod", ".md", ".json", ".csv", ".py", ".ps1"}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"JSON 重复键 {key}")
        result[key] = value
    return result


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)


def save_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def iter_source_files() -> Iterator[Path]:
    for base in SOURCE_ROOTS:
        for p in sorted(base.rglob("*")):
            if p.is_file() and p.name != "AGENTS.md":
                yield p


def source_relative(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def read_utf8(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


ENTRY = re.compile(r'\s*([A-Za-z0-9_.-]+):\d*\s+"((?:[^"\\]++|\\.)*+)"\s*(?:#.*)?')


def legacy_words(errors):
    """Keep the historical dictionaries separate from version-specific replacements."""
    for base in SOURCE_ROOTS:
        for path in base.rglob("*.yml"):
            rel = source_relative(path)
            language = None
            for no, line in enumerate(read_utf8(path).splitlines(), 1):
                if not line.strip() or line.lstrip().startswith("#"):
                    continue
                if language is None:
                    if not re.fullmatch(r"l_[a-z_]+:", line.strip()):
                        errors.append(f"语言头异常: {rel}:{no}")
                        language = 'UNKNOWN'
                        continue
                    language = line.strip()[:-1]
                    continue
                match = ENTRY.fullmatch(line)
                if not match:
                    errors.append(f"非法本地化行或非ASCII键: {rel}:{no}: {line[:100]}")
                    continue
                yield language, rel, no, *match.groups()
            if language is None:
                errors.append(f"缺少语言头: {rel}")


@dataclass(frozen=True)
class ScriptToken:
    value: str
    line: int
    quoted: bool = False


# Match literals before punctuation. A standalone quote is always an unterminated string.
_QUOTED = r'"(?:[^"\\]++|\\[\s\S])*+"'
_ATOM = _QUOTED + r'|[{}="]|[^ \t\r\n{}=#"]+'
_TOKENS = re.compile(r'#[^\n]*|(' + _ATOM + ')')
_LINES = re.compile(r'#[^\n]*|(\n|' + _ATOM + ')')
STRUCTURE = re.compile(r'#[^\n]*|' + _QUOTED + r'|[{}"]')


def script_values(text: str) -> list[str]:
    """The semantic comparison needs values only, not a line record for every token."""
    values = list(filter(None, _TOKENS.findall(text)))
    if '"' in values:
        raise ValueError("脚本引号未闭合")
    return values


def lex_script(text: str) -> list[ScriptToken]:
    """Tokenize Paradox script while dropping comments and whitespace."""
    out = []
    line = 1
    for value in _LINES.findall(text):
        if not value:
            continue
        if value == "\n":
            line += 1
            continue
        quoted = value[0] == '"'
        if value == '"':
            raise ValueError(f"脚本引号未闭合，第 {line} 行")
        out.append(ScriptToken(value, line, quoted))
        if quoted:
            line += value.count("\n")
    return out


def normalize_script_without_desc(text: str) -> list[str]:
    values = script_values(text)
    result = []
    i = 0
    while i < len(values):
        if (values[i] == "desc" and i + 2 < len(values)
                and values[i+1] == "=" and values[i+2] not in ("{", "}", "=")):
            i += 3
        else:
            result.append(values[i])
            i += 1
    return result


def iter_desc_assignments(text: str):
    """Yield (line, value, ancestor block names) for scalar desc assignments."""
    stack = []
    previous = current = None
    line = 1
    for value in _LINES.findall(text):
        if not value:
            continue
        if value == "\n":
            line += 1
            continue
        if value == '"':
            raise ValueError(f"脚本引号未闭合，第 {line} 行")
        if value == "{":
            stack.append(previous if current == "=" and previous else "<anonymous>")
        elif value == "}":
            if stack:
                stack.pop()
        elif previous == "desc" and current == "=" and value != "=":
            yield desc_line, value, tuple(stack)
        if value == "desc":
            desc_line = line
        if value[0] == '"':
            line += value.count("\n")
        previous, current = current, value


def run_git(args: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args], cwd=ROOT, text=True, encoding="utf-8", errors="replace",
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=check
    )


def git_available() -> bool:
    if not (ROOT / ".git").exists():
        return False
    try:
        run_git(["rev-parse", "--is-inside-work-tree"])
        return True
    except Exception:
        return False


def resolve_diff_base(explicit: str | None = None) -> str | None:
    if not git_available():
        return None
    if explicit:
        run_git(["rev-parse", "--verify", explicit])
        return explicit
    env = os.environ.get("CBIO_DIFF_BASE")
    if env:
        run_git(["rev-parse", "--verify", env])
        return env
    evidence = ROOT / "audit/allowlists/diff_exceptions.json"
    if evidence.is_file():
        base = load_json(evidence).get("base_commit")
        if base is not None:
            if not isinstance(base, str) or not re.fullmatch(r"[0-9a-f]{40}", base):
                raise ValueError("版本重建基准必须是完整 Git 提交 SHA")
            run_git(["merge-base", "--is-ancestor", base, "HEAD"])
            return base
    branch = run_git(["branch", "--show-current"]).stdout.strip()
    if branch and branch != "main":
        for main in ("origin/main", "main"):
            result = run_git(["merge-base", "HEAD", main], check=False)
            if result.returncode == 0:
                return result.stdout.strip()
    try:
        tags = run_git(["tag", "--merged", "HEAD", "--list", "*-stable", "--sort=-creatordate"]).stdout.splitlines()
        if tags:
            return tags[0].strip()
    except Exception:
        pass
    return "HEAD"


def changed_source_paths(base: str | None = None) -> list[str]:
    resolved = resolve_diff_base(base)
    if not resolved:
        return []
    cp = run_git(["-c", "core.quotePath=false", "diff", "--no-renames", "--name-only", resolved, "--", "src"])
    paths = {x.strip().replace("\\", "/") for x in cp.stdout.splitlines() if x.strip()}
    untracked = run_git(["-c", "core.quotePath=false", "ls-files", "--others", "--exclude-standard", "--", "src"]).stdout.splitlines()
    paths.update(x.strip().replace("\\", "/") for x in untracked if x.strip())
    return sorted(paths)


def find_vanilla_reference() -> Path | None:
    env = os.environ.get("HOI4_VANILLA_PATH")
    if env:
        p = Path(env).expanduser()
        if not p.exists():
            raise FileNotFoundError(f"HOI4_VANILLA_PATH 指定的原版参考不存在: {p}")
        return p
    cfg = ROOT / "reference" / "vanilla_path.json"
    if cfg.exists():
        data = load_json(cfg)
        p = Path(data["path"]).expanduser()
        if p.exists():
            return p
    return None
