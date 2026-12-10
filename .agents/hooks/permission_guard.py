#!/usr/bin/env python3
"""Antigravity PreToolUse permission guard for '오늘의 빵' lab app.

Enforces folder-level write/edit deny/allow/ask rules and command allow/force_ask
rules defined in AGENTS.md / CLAUDE.md.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

# Repo root is the parent of `.agents/`
APP_ROOT = Path(__file__).resolve().parents[2]

WRITE_TOOLS = {
    "write_file",
    "edit_file",
    "write_to_file",
    "replace_file_content",
    "multi_replace_file_content",
}

DENIED_EXACT_FILES = {
    "catalog/tests/factories.py",
    "catalog/tests/pages.py",
    "catalog/tests/pricing_flow.py",
    "reservations/tests/factories.py",
    "reservations/tests/pages.py",
    "reservations/tests/flow.py",
    "catalog/seeding.py",
    "reservations/seeding.py",
    "bakery/diagnostics.py",
}

SHELL_META_RE = re.compile(r"[;&|<>`\n]|\$\(")

PYTHON_BIN_PATTERN = (
    r"(?:\./)?(?:\.venv/bin/python(?:3)?|\.\\\.venv\\Scripts\\python\.exe|\.venv/Scripts/python\.exe)"
)

ALLOWED_COMMAND_PATTERNS = [
    re.compile(r"^git\s+(?:status|diff|log|show)(?:\s+.*)?$"),
    re.compile(rf"^{PYTHON_BIN_PATTERN}\s+harness[/\\](?:check|measure|mutate)\.py(?:\s+.*)?$"),
    re.compile(rf"^{PYTHON_BIN_PATTERN}\s+manage\.py\s+(?:check|test)(?:\s+.*)?$"),
]

FORCE_ASK_COMMAND_PATTERNS = [
    (re.compile(r"\bmanage\.py\s+seed\b"), "데이터를 초기화하는 seed 명령은 실행 전 확인이 필요합니다."),
    (re.compile(r"(?:^|\s)(?:pip3?|python3?\s+-m\s+pip)\b"), "패키지 설치(pip)는 실행 전 확인이 필요합니다."),
    (re.compile(r"\bgit\s+(?:commit|tag|push|reset|rebase|checkout\s+--)\b"), "커밋·태그 등 git 변경 명령은 참여자 요청 시에만 실행합니다."),
]


def respond(decision: str, reason: str = "") -> None:
    payload = {"decision": decision}
    if reason:
        payload["reason"] = reason
    sys.stdout.write(json.dumps(payload, ensure_ascii=False))
    sys.exit(0)


def check_file_write(args: dict) -> None:
    raw_path = args.get("Path") or args.get("TargetFile") or args.get("path") or ""
    if not raw_path:
        respond("ask", "대상 파일 경로를 확인할 수 없어 사용자 승인을 요청합니다.")

    target = Path(raw_path)
    if not target.is_absolute():
        target = (APP_ROOT / target).resolve()
    else:
        target = target.resolve()

    try:
        rel = target.relative_to(APP_ROOT).as_posix()
    except ValueError:
        respond("deny", f"app 폴더 밖의 파일({raw_path})은 생성하거나 수정할 수 없습니다.")
        return

    # 1. Hard deny rules
    if rel == "docs" or rel.startswith("docs/"):
        respond("deny", f"업무 문서({rel})는 읽기 전용이며 수정할 수 없습니다.")

    if rel.startswith("harness/") and rel.endswith(".py"):
        respond("deny", f"검증 도구 코드({rel})는 수정할 수 없습니다.")

    if rel in DENIED_EXACT_FILES:
        respond("deny", f"보호 대상 파일({rel})은 수정할 수 없습니다.")

    # 2. Auto-allow rules
    if rel.startswith("notes/"):
        respond("allow", f"메모 폴더({rel})는 묻지 않고 쓸 수 있습니다.")

    # 3. Force-ask for harness/config/skill edits
    if rel.startswith(".agents/") or rel.startswith(".claude/") or rel in {"AGENTS.md", "CLAUDE.md"}:
        respond("force_ask", f"에이전트 설정/스킬 파일({rel}) 수정은 매번 사용자 확인이 필요합니다.")

    # 4. Ask for CONTRACT-N.md, tests, and app code
    if re.fullmatch(r"harness/CONTRACT-\d+\.md", rel):
        respond("ask", f"검증 기준({rel}) 변경은 사용자 확인 후 승인받아야 합니다.")

    if rel.startswith("catalog/tests/") or rel.startswith("reservations/tests/"):
        respond("ask", f"테스트 파일({rel}) 변경은 사용자 확인이 필요합니다.")

    respond("ask", f"앱 코드({rel}) 수정은 사용자 확인이 필요합니다.")


def check_run_command(args: dict) -> None:
    cmd = (args.get("CommandLine") or "").strip()
    if not cmd:
        respond("ask", "비어 있는 명령은 사용자 확인이 필요합니다.")

    # Block auto-allow on chained commands or redirections
    if SHELL_META_RE.search(cmd):
        respond("ask", "명령 연결(;, &&, ||, |)이나 리다이렉션이 포함되어 사용자 확인이 필요합니다.")

    # Explicitly force-ask on destructive / restricted commands
    for pattern, reason in FORCE_ASK_COMMAND_PATTERNS:
        if pattern.search(cmd):
            respond("force_ask", reason)

    # Auto-allow documented read-only git and harness/django check commands
    for pattern in ALLOWED_COMMAND_PATTERNS:
        if pattern.match(cmd):
            respond("allow", "AGENTS.md에 허용된 검사/조회 명령입니다.")

    respond("ask", "허용 목록에 없는 명령은 실행 전 사용자 확인이 필요합니다.")


def main() -> None:
    try:
        data = json.load(sys.stdin)
    except Exception:
        respond("ask", "훅 입력 파싱 실패로 사용자 확인으로 전환합니다.")
        return

    tool_call = data.get("toolCall") or {}
    tool_name = tool_call.get("name", "")
    args = tool_call.get("args") or {}

    if tool_name in WRITE_TOOLS:
        check_file_write(args)
    elif tool_name == "run_command":
        check_run_command(args)
    else:
        respond("allow")


if __name__ == "__main__":
    main()
