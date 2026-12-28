"""Human-reviewed, non-applying code patch proposals."""
import ast
import base64
import difflib
import hashlib
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import PurePosixPath
from typing import Literal, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from .db import connect
from .config import VERSAL_GITHUB_TOKEN, VERSAL_GITHUB_REPOSITORY, VERSAL_GITHUB_BASE_BRANCH
from .security import auth

router = APIRouter(prefix="/v1/skills", tags=["skills"])

ALLOWED_SUFFIXES = {
    "python": {".py"},
    "javascript": {".js", ".mjs", ".cjs"},
    "typescript": {".ts", ".tsx"},
    "json": {".json"},
}
ALLOWED_PATCH_ROOTS = ("backend/app/", "backend/tests/", "web/", "scripts/")
PROTECTED_PATCH_PATHS = {
    "backend/app/main.py",
    "backend/app/config.py",
    "backend/app/security.py",
    "backend/app/db.py",
    "backend/app/patch_proposals.py",
    "backend/app/github_patch_publish.py",
}
PROTECTED_PATH_PARTS = {".github", "migrations", "secrets", "infra", "deploy"}

SECRET_PATTERNS = (
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/-]{12,}"),
    re.compile(r"(?i)\b(?:sk-[A-Za-z0-9_-]{12,}|gh[pousr]_[A-Za-z0-9]{20,})\b"),
    re.compile(r"(?i)\b(?:password|пароль|api[_ -]?key|токен|secret)\s*[:=]\s*['\"]?\S+"),
)

class PatchProposalIn(BaseModel):
    session_id: str = Field(default="default", min_length=1, max_length=128)
    file_path: str = Field(min_length=1, max_length=240)
    language: Literal["python", "javascript", "typescript", "json"]
    original_source: str = Field(max_length=24000)
    proposed_source: str = Field(min_length=1, max_length=24000)
    rationale: str = Field(default="", max_length=1200)

class PatchDecisionIn(BaseModel):
    session_id: str = Field(default="default", min_length=1, max_length=128)
    decision: Literal["approve", "reject"]
    note: Optional[str] = Field(default=None, max_length=500)

def validate_patch_input(body: PatchProposalIn):
    path = PurePosixPath(body.file_path)
    if path.is_absolute() or ".." in path.parts or "\\" in body.file_path:
        raise ValueError("Недопустимый путь к файлу.")
    normalized_path = path.as_posix()
    if not any(normalized_path.startswith(root) for root in ALLOWED_PATCH_ROOTS):
        raise ValueError("Изменения разрешены только внутри backend/app, backend/tests, web или scripts.")
    if normalized_path in PROTECTED_PATCH_PATHS or any(part.lower() in PROTECTED_PATH_PARTS for part in path.parts):
        raise ValueError("Этот системный или инфраструктурный файл защищён от автоматического изменения.")
    if not path.parts or path.suffix.lower() not in ALLOWED_SUFFIXES[body.language]:
        raise ValueError("Расширение файла не соответствует выбранному языку.")
    if not body.original_source.strip() or not body.proposed_source.strip():
        raise ValueError("Исходный и предлагаемый код не должны быть пустыми.")
    for value in (body.original_source, body.proposed_source, body.rationale):
        if any(pattern.search(value) for pattern in SECRET_PATTERNS):
            raise ValueError("В заявке обнаружены возможные секреты. Удалите их перед отправкой.")
    if body.original_source == body.proposed_source:
        raise ValueError("Изменений нет.")
    diff = "".join(difflib.unified_diff(
        body.original_source.splitlines(keepends=True),
        body.proposed_source.splitlines(keepends=True),
        fromfile="a/" + body.file_path,
        tofile="b/" + body.file_path,
        n=3,
    ))
    if not diff or len(diff) > 32000:
        raise ValueError("Размер подготовленного diff превышает допустимый предел.")
    return diff

def validate_proposed_source(language: str, source: str) -> dict:
    """Perform non-executing syntax validation; never run proposed code."""
    try:
        if language == "python":
            ast.parse(source, filename="<versal-proposal>", mode="exec")
            return {"status": "passed", "checks": ["python_ast_parse"], "execution": False}
        if language == "json":
            json.loads(source)
            return {"status": "passed", "checks": ["json_parse"], "execution": False}
        if language in {"javascript", "typescript"}:
            return {
                "status": "manual_ci_required",
                "checks": [],
                "execution": False,
                "reason": "Для JavaScript/TypeScript требуется изолированная проверка в CI; серверный валидатор не исполняет код.",
            }
        return {"status": "manual_ci_required", "checks": [], "execution": False}
    except (SyntaxError, ValueError, TypeError, RecursionError) as exc:
        return {
            "status": "failed",
            "checks": [language + "_syntax"],
            "execution": False,
            "error": str(exc)[:500],
        }


@router.post("/patch-proposals/{proposal_id}/validate", dependencies=[Depends(auth)])
def validate_patch_proposal(
    proposal_id: str,
    session_id: str = Query(default="default", min_length=1, max_length=128),
):
    with connect() as db:
        row = db.execute(
            "SELECT language, original_source, proposed_source, proposed_sha256, status "
            "FROM code_patch_proposals WHERE id = ? AND session_id = ?",
            (proposal_id, session_id),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Заявка не найдена.")
        if row["status"] != "pending":
            raise HTTPException(409, "Проверять можно только ожидающую решения заявку.")
        actual_hash = hashlib.sha256(row["proposed_source"].encode("utf-8")).hexdigest()
        if actual_hash != row["proposed_sha256"]:
            raise HTTPException(409, "Контрольная сумма предлагаемого кода не совпадает.")
        report = assess_patch_candidate(row["language"], row["original_source"], row["proposed_source"])
        if report["status"] == "eligible_for_review":
            report["status"] = "passed"
        db.execute(
            "UPDATE code_patch_proposals SET validation_status = ?, validation_report = ? "
            "WHERE id = ? AND session_id = ? AND status = 'pending'",
            (report["status"], json.dumps(report, ensure_ascii=False), proposal_id, session_id),
        )
    return {
        "proposal_id": proposal_id,
        **report,
        "code_executed": False,
        "files_modified": False,
        "note": "Синтаксическая проверка не заменяет тесты CI, ревью безопасности или проверку в staging.",
    }



MAX_PATCH_AST_NODES = 5000
MAX_PATCH_AST_DEPTH = 100

# Conservative growth budgets for machine-proposed changes. Exceeding any budget
# holds the proposal for a smaller, separately reviewed patch.
MAX_PATCH_ADDED_LINES = 200
MAX_PATCH_CHANGED_LINES = 200
MAX_PATCH_ADDED_AST_NODES = 1500
MAX_PATCH_ADDED_FUNCTIONS = 25
MAX_PATCH_ADDED_CLASSES = 10


def _bounded_ast_nodes(tree: ast.AST) -> list:
    """Walk an AST with explicit complexity limits to avoid pathological inputs."""
    nodes = []
    stack = [(tree, 0)]
    while stack:
        node, depth = stack.pop()
        if depth > MAX_PATCH_AST_DEPTH:
            raise ValueError("AST depth exceeds the static analysis limit.")
        nodes.append(node)
        if len(nodes) > MAX_PATCH_AST_NODES:
            raise ValueError("AST node count exceeds the static analysis limit.")
        stack.extend((child, depth + 1) for child in ast.iter_child_nodes(node))
    return nodes


def _source_metrics(language: str, source: str) -> dict:
    if language == "python":
        tree = ast.parse(source, filename="<versal-experiment>", mode="exec")
        nodes = _bounded_ast_nodes(tree)
        aliases = {}
        imported_modules = set()
        for node in nodes:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    local_name = alias.asname or alias.name.split(".")[0]
                    aliases[local_name] = alias.name
                    imported_modules.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported_modules.add(node.module.split(".")[0])
                for alias in node.names:
                    local_name = alias.asname or alias.name
                    aliases[local_name] = node.module + "." + alias.name
        calls = set()
        forbidden_names = {"eval", "exec", "compile", "__import__", "system", "popen", "fork"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                try:
                    call_name = ast.unparse(node.func)
                except Exception:
                    call_name = type(node.func).__name__
                first, separator, remainder = call_name.partition(".")
                if first in aliases:
                    call_name = aliases[first] + (separator + remainder if separator else "")
                calls.add(call_name)
                # Catch dynamic attribute lookup such as getattr(builtins, "eval").
                if call_name.rsplit(".", 1)[-1] == "getattr" and len(node.args) >= 2:
                    key_node = node.args[1]
                    if isinstance(key_node, ast.Constant) and isinstance(key_node.value, str):
                        if key_node.value in forbidden_names or key_node.value.startswith(("spawn", "exec")):
                            calls.add("dynamic_lookup." + key_node.value)
            # Catch direct dictionary access to Python's builtins namespace.
            if isinstance(node, ast.Subscript):
                owner = node.value
                owner_name = ast.unparse(owner) if hasattr(ast, "unparse") else ""
                key_node = node.slice
                if (owner_name in {"__builtins__", "builtins", "builtins.__dict__"}
                        and isinstance(key_node, ast.Constant)
                        and isinstance(key_node.value, str)
                        and (key_node.value in forbidden_names or key_node.value.startswith(("spawn", "exec")))):
                    calls.add("dynamic_lookup." + key_node.value)
        calls = sorted(calls)
        imports = sorted(imported_modules)
        return {"lines": len(source.splitlines()), "ast_nodes": len(nodes),
                "functions": sum(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) for n in nodes),
                "classes": sum(isinstance(n, ast.ClassDef) for n in nodes),
                "imports": imports, "calls": calls}
    if language == "json":
        parsed = json.loads(source)
        return {"lines": len(source.splitlines()), "top_level_type": type(parsed).__name__,
                "top_level_items": len(parsed) if isinstance(parsed, (dict, list)) else 1}
    return {"lines": len(source.splitlines()), "static_parser": "not_available"}


def assess_patch_candidate(language: str, original_source: str, proposed_source: str) -> dict:
    """Static comparison only: never execute candidate code."""
    checks, baseline, candidate = {}, {}, {}
    try:
        baseline = _source_metrics(language, original_source)
        checks["baseline_syntax_valid"] = True
    except (SyntaxError, ValueError, TypeError, RecursionError) as exc:
        checks["baseline_syntax_valid"] = False
        checks["baseline_error"] = str(exc)[:300]
    try:
        candidate = _source_metrics(language, proposed_source)
        checks["candidate_syntax_valid"] = True
    except (SyntaxError, ValueError, TypeError, RecursionError) as exc:
        checks["candidate_syntax_valid"] = False
        checks["candidate_error"] = str(exc)[:300]
    forbidden_call_names = {"eval", "exec", "compile", "__import__", "system", "popen", "fork"}
    bad_calls = sorted({
        call for call in candidate.get("calls", [])
        if call.rsplit(".", 1)[-1] in forbidden_call_names
        or call.rsplit(".", 1)[-1].startswith(("spawn", "exec", "create_subprocess"))
    })
    bad_imports = sorted(set(candidate.get("imports", [])) & {"subprocess", "ctypes", "pty"})
    checks["no_dynamic_code_execution_primitives"] = not bad_calls
    checks["no_high_risk_runtime_imports"] = not bad_imports
    checks["candidate_parser_supported"] = language in {"python", "json"}
    deltas = {
        key: candidate.get(key, 0) - baseline.get(key, 0)
        for key in ("lines", "ast_nodes", "functions", "classes")
        if isinstance(candidate.get(key, 0), int)
        and not isinstance(candidate.get(key, 0), bool)
        and isinstance(baseline.get(key, 0), int)
        and not isinstance(baseline.get(key, 0), bool)
    }
    change_diff = difflib.unified_diff(
        original_source.splitlines(), proposed_source.splitlines(), lineterm=""
    )
    deltas["changed_lines"] = sum(
        1 for line in change_diff
        if (line.startswith("+") and not line.startswith("+++"))
        or (line.startswith("-") and not line.startswith("---"))
    )
    budget_limits = {
        "lines": MAX_PATCH_ADDED_LINES,
        "changed_lines": MAX_PATCH_CHANGED_LINES,
        "ast_nodes": MAX_PATCH_ADDED_AST_NODES,
        "functions": MAX_PATCH_ADDED_FUNCTIONS,
        "classes": MAX_PATCH_ADDED_CLASSES,
    }
    budget_violations = []
    for metric, limit in budget_limits.items():
        increase = max(0, deltas.get(metric, 0))
        if increase > limit:
            budget_violations.append({
                "metric": metric,
                "increase": increase,
                "limit": limit,
            })
    checks["change_budget_within_limits"] = not budget_violations
    passed = all(checks.get(k) is True for k in (
        "baseline_syntax_valid", "candidate_syntax_valid",
        "no_dynamic_code_execution_primitives", "no_high_risk_runtime_imports",
        "candidate_parser_supported", "change_budget_within_limits"))
    status = "manual_ci_required" if not checks["candidate_parser_supported"] else ("eligible_for_review" if passed else "held")
    return {"status": status, "checks": checks, "baseline_metrics": baseline,
            "candidate_metrics": candidate, "metrics_delta": deltas,
            "change_budget": budget_limits, "budget_violations": budget_violations,
            "detected_forbidden_calls": bad_calls, "detected_high_risk_imports": bad_imports,
            "execution": False, "provider_calls": 0, "production_changes": False,
            "limitations": ["Статическая проверка не заменяет CI и runtime-тесты.",
                            "Размер кода не является метрикой качества.",
                            "Результат допускает только ручное рассмотрение."]}


@router.post("/patch-proposals/{proposal_id}/experiment", dependencies=[Depends(auth)])
def run_patch_experiment(proposal_id: str, session_id: str = Query(default="default", min_length=1, max_length=128)):
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM code_patch_proposals WHERE id = ? AND session_id = ?",
                         (proposal_id, session_id)).fetchone()
        if not row:
            raise HTTPException(404, "Заявка не найдена.")
        if row["status"] != "pending":
            raise HTTPException(409, "Эксперимент доступен только для ожидающей заявки.")
        actual_hash = hashlib.sha256(row["proposed_source"].encode("utf-8")).hexdigest()
        if actual_hash != row["proposed_sha256"]:
            raise HTTPException(409, "Контрольная сумма предлагаемого кода не совпадает.")
        report = assess_patch_candidate(row["language"], row["original_source"], row["proposed_source"])
        report_json = json.dumps(report, ensure_ascii=False)
        db.execute("INSERT INTO patch_experiments (proposal_id, session_id, status, report_json) VALUES (?, ?, ?, ?)",
                   (proposal_id, session_id, report["status"], report_json))
        validation_status = "passed" if report["status"] == "eligible_for_review" else report["status"]
        db.execute("UPDATE code_patch_proposals SET validation_status = ?, validation_report = ? "
                   "WHERE id = ? AND session_id = ? AND status = 'pending'",
                   (validation_status, report_json, proposal_id, session_id))
        experiment_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
    return {"experiment_id": experiment_id, "proposal_id": proposal_id, **report,
            "approval_required": True, "code_executed": False, "files_modified": False}


@router.get("/patch-proposals/{proposal_id}/experiments", dependencies=[Depends(auth)])
def list_patch_experiments(proposal_id: str, session_id: str = Query(default="default", min_length=1, max_length=128),
                           limit: int = Query(default=10, ge=1, le=50)):
    with connect() as db:
        exists = db.execute("SELECT 1 FROM code_patch_proposals WHERE id = ? AND session_id = ?",
                            (proposal_id, session_id)).fetchone()
        if not exists:
            raise HTTPException(404, "Заявка не найдена.")
        rows = db.execute("SELECT id, status, report_json, created_at FROM patch_experiments "
                          "WHERE proposal_id = ? AND session_id = ? ORDER BY id DESC LIMIT ?",
                          (proposal_id, session_id, limit)).fetchall()
    items = []
    for row in rows:
        item = dict(row)
        try:
            item["report"] = json.loads(item.pop("report_json"))
        except (TypeError, ValueError):
            item["report"] = {}
            item.pop("report_json", None)
        items.append(item)
    return {"items": items, "count": len(items)}


def init_patch_proposals_db():
    with connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS code_patch_proposals (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                file_path TEXT NOT NULL,
                language TEXT NOT NULL,
                base_sha256 TEXT NOT NULL,
                proposed_sha256 TEXT NOT NULL,
                proposed_source TEXT NOT NULL DEFAULT '',
                diff_text TEXT NOT NULL,
                rationale TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pending'
                    CHECK(status IN ('pending', 'approved', 'rejected')),
                review_note TEXT NOT NULL DEFAULT '',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                reviewed_at DATETIME,
                application_branch TEXT NOT NULL DEFAULT '',
                application_pr_url TEXT NOT NULL DEFAULT '',
                applied_at DATETIME
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS patch_experiments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                proposal_id TEXT NOT NULL,
                session_id TEXT NOT NULL,
                status TEXT NOT NULL,
                report_json TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        db.execute("CREATE INDEX IF NOT EXISTS patch_experiments_proposal ON patch_experiments(proposal_id, session_id, id)")
        columns = {row['name'] for row in db.execute('PRAGMA table_info(code_patch_proposals)')}
        for name, definition in {
            'proposed_source': "TEXT NOT NULL DEFAULT ''",
            'original_source': "TEXT NOT NULL DEFAULT ''",
            'application_branch': "TEXT NOT NULL DEFAULT ''",
            'application_pr_url': "TEXT NOT NULL DEFAULT ''",
            'applied_at': 'DATETIME',
            'validation_status': "TEXT NOT NULL DEFAULT 'unvalidated'",
            'validation_report': "TEXT NOT NULL DEFAULT '{}'",
        }.items():
            if name not in columns:
                db.execute('ALTER TABLE code_patch_proposals ADD COLUMN ' + name + ' ' + definition)
        db.execute("""
            CREATE INDEX IF NOT EXISTS code_patch_proposals_session_status
            ON code_patch_proposals(session_id, status, created_at)
        """)

@router.post("/patch-proposals", dependencies=[Depends(auth)])
def create_patch_proposal(body: PatchProposalIn):
    try:
        diff = validate_patch_input(body)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    proposal_id = str(uuid4())
    base_hash = hashlib.sha256(body.original_source.encode("utf-8")).hexdigest()
    proposed_hash = hashlib.sha256(body.proposed_source.encode("utf-8")).hexdigest()
    with connect() as db:
        db.execute(
            "INSERT INTO code_patch_proposals "
            "(id, session_id, file_path, language, base_sha256, proposed_sha256, original_source, proposed_source, diff_text, rationale) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (proposal_id, body.session_id, body.file_path, body.language,
             base_hash, proposed_hash, body.original_source, body.proposed_source, diff, body.rationale.strip()),
        )
    return {
        "proposal_id": proposal_id,
        "status": "pending",
        "file_path": body.file_path,
        "base_sha256": base_hash,
        "proposed_sha256": proposed_hash,
        "diff": diff,
        "files_modified": False,
        "code_executed": False,
        "approval_required": True,
        "validation_status": "unvalidated",
    }

@router.get("/patch-proposals", dependencies=[Depends(auth)])
def list_patch_proposals(
    session_id: str = Query(default="default", min_length=1, max_length=128),
    status: Optional[Literal["pending", "approved", "rejected"]] = None,
):
    with connect() as db:
        if status:
            rows = db.execute(
                "SELECT id, file_path, language, base_sha256, proposed_sha256, rationale, status, "
                "review_note, validation_status, validation_report, created_at, reviewed_at FROM code_patch_proposals "
                "WHERE session_id = ? AND status = ? ORDER BY created_at DESC LIMIT 50",
                (session_id, status),
            ).fetchall()
        else:
            rows = db.execute(
                "SELECT id, file_path, language, base_sha256, proposed_sha256, rationale, status, "
                "review_note, validation_status, validation_report, created_at, reviewed_at FROM code_patch_proposals "
                "WHERE session_id = ? ORDER BY created_at DESC LIMIT 50",
                (session_id,),
            ).fetchall()
    return {"items": [dict(row) for row in rows]}

@router.get("/patch-proposals/{proposal_id}", dependencies=[Depends(auth)])
def get_patch_proposal(
    proposal_id: str,
    session_id: str = Query(default="default", min_length=1, max_length=128),
):
    with connect() as db:
        row = db.execute(
            "SELECT id, file_path, language, base_sha256, proposed_sha256, diff_text, "
            "rationale, status, review_note, validation_status, validation_report, created_at, reviewed_at "
            "FROM code_patch_proposals WHERE id = ? AND session_id = ?",
            (proposal_id, session_id),
        ).fetchone()
    if not row:
        raise HTTPException(404, "Заявка не найдена.")
    result = dict(row)
    result["diff"] = result.pop("diff_text")
    return result

@router.post("/patch-proposals/{proposal_id}/decision", dependencies=[Depends(auth)])
def decide_patch_proposal(proposal_id: str, body: PatchDecisionIn):
    status = "approved" if body.decision == "approve" else "rejected"
    note = (body.note or "").strip()
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT status, validation_status FROM code_patch_proposals WHERE id = ? AND session_id = ?",
            (proposal_id, body.session_id),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Заявка не найдена.")
        if row["status"] != "pending":
            raise HTTPException(409, "Решение по этой заявке уже принято.")
        if body.decision == "approve" and row["validation_status"] != "passed":
            raise HTTPException(409, "Нельзя одобрить патч без успешной статической проверки.")
        db.execute(
            "UPDATE code_patch_proposals SET status = ?, review_note = ?, "
            "reviewed_at = CURRENT_TIMESTAMP WHERE id = ? AND session_id = ? AND status = 'pending'",
            (status, note, proposal_id, body.session_id),
        )
    return {
        "proposal_id": proposal_id,
        "status": status,
        "files_modified": False,
        "code_executed": False,
        "note": "Одобрение сохраняет решение, но не применяет патч. Применение будет отдельным действием.",
    }
