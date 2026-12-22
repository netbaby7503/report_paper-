"""Self-diagnostic health checker for Report Paper Studio (`report_paper doctor`)."""

from __future__ import annotations

import os
import socket
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from report_paper import __version__
from report_paper.audit_engine import audit_budget, audit_sources, inspect_offline_fallback
from report_paper.quality_scorer import CANONICAL_ROLE_IDS
from report_paper.roles_registry import discover_manuscripts, load_roles_manifest

REQUIRED_WEB_ASSETS: tuple[str, ...] = ("index.html", "styles.css", "app.js")


def _check_python_runtime() -> dict[str, Any]:
    ver = sys.version_info
    ver_str = f"{ver.major}.{ver.minor}.{ver.micro}"
    ok = (ver.major, ver.minor) >= (3, 10)
    return {
        "id": "python_runtime",
        "name": "Python 运行时 (>= 3.10)",
        "status": "PASS" if ok else "FAIL",
        "detail": (
            f"Python {ver_str} 满足 >= 3.10 要求"
            if ok
            else f"Python {ver_str} 过低，需要 >= 3.10"
        ),
    }


def _check_roles_and_manifest(repo_root: Path) -> dict[str, Any]:
    if not repo_root.is_dir():
        return {
            "id": "roles_and_manifest",
            "name": "仓库根目录与五角色规范",
            "status": "FAIL",
            "detail": f"仓库目录不存在：{repo_root}",
        }

    manifest_path = repo_root / "roles" / "manifest.json"
    manifest = load_roles_manifest(repo_root)
    missing_skills = [
        role_id
        for role_id in CANONICAL_ROLE_IDS
        if not (repo_root / "roles" / role_id / "SKILL.md").is_file()
    ]

    issues: list[str] = []
    if not manifest_path.is_file():
        issues.append("缺少 roles/manifest.json")
    elif manifest is None:
        issues.append("roles/manifest.json 解析失败或缺少 stages 列表")
    if missing_skills:
        issues.append(f"缺少角色 SKILL.md：{', '.join(missing_skills)}")

    if issues:
        return {
            "id": "roles_and_manifest",
            "name": "仓库根目录与五角色规范",
            "status": "FAIL",
            "detail": "；".join(issues),
        }

    stage_count = len(manifest.get("stages", [])) if manifest else 0
    return {
        "id": "roles_and_manifest",
        "name": "仓库根目录与五角色规范",
        "status": "PASS",
        "detail": f"roles/manifest.json 有效（{stage_count} 个阶段），全部 5 个核心角色 SKILL.md 完整",
    }


def _check_manuscripts_and_budget(repo_root: Path) -> dict[str, Any]:
    manuscripts = discover_manuscripts(repo_root)
    budget = audit_budget(repo_root)
    status = str(budget.get("status") or "WARN")
    computed = budget.get("computed_minutes", 0)
    target = budget.get("target_minutes", 150)
    sections_count = len(budget.get("sections") or [])

    if not manuscripts:
        return {
            "id": "manuscripts_and_budget",
            "name": "主讲稿与时长预算审计",
            "status": "FAIL",
            "detail": "未在 outputs/ 目录下发现任何 Markdown 讲稿",
        }

    if status == "PASS":
        return {
            "id": "manuscripts_and_budget",
            "name": "主讲稿与时长预算审计",
            "status": "PASS",
            "detail": (
                f"发现 {len(manuscripts)} 份讲稿/产物；主讲稿预算 PASS"
                f"（{computed}/{target} 分钟，{sections_count} 段）"
            ),
        }

    if status == "WARN":
        return {
            "id": "manuscripts_and_budget",
            "name": "主讲稿与时长预算审计",
            "status": "WARN",
            "detail": (
                f"发现 {len(manuscripts)} 份讲稿/产物；主讲稿预算 WARN"
                f"（{computed}/{target} 分钟，{sections_count} 段）"
            ),
        }

    return {
        "id": "manuscripts_and_budget",
        "name": "主讲稿与时长预算审计",
        "status": "FAIL",
        "detail": (
            f"主讲稿预算核验失败（{computed}/{target} 分钟，状态 {status}）"
        ),
    }


def _check_sources_manifest(repo_root: Path) -> dict[str, Any]:
    sources_path = repo_root / "sources.yaml"
    if not sources_path.is_file():
        return {
            "id": "sources_manifest",
            "name": "来源清单 sources.yaml 结构校验",
            "status": "FAIL",
            "detail": "缺少仓库根目录 sources.yaml 文件",
        }

    report = audit_sources(repo_root)
    total = int(report.get("total") or 0)
    verified = int(report.get("verified") or 0)
    pending = int(report.get("pending") or 0)
    errors = int(report.get("errors") or 0)
    overlay_verified = int(report.get("overlay_verified_count") or 0)

    if errors > 0 or total == 0:
        return {
            "id": "sources_manifest",
            "name": "来源清单 sources.yaml 结构校验",
            "status": "FAIL",
            "detail": f"sources.yaml 结构异常：total={total}, errors={errors}",
        }

    overlay_hint = f"，人工叠加已核 {overlay_verified}" if overlay_verified > 0 else ""
    return {
        "id": "sources_manifest",
        "name": "来源清单 sources.yaml 结构校验",
        "status": "PASS",
        "detail": f"0 结构错误（共 {total} 条：原始已核 {verified}，待核 {pending}{overlay_hint}）",
    }


def _check_web_assets(repo_root: Path) -> dict[str, Any]:
    web_dir = repo_root / "web"
    missing: list[str] = []
    empty: list[str] = []
    for filename in REQUIRED_WEB_ASSETS:
        target = web_dir / filename
        if not target.is_file():
            missing.append(filename)
        elif target.stat().st_size == 0:
            empty.append(filename)

    if missing or empty:
        parts: list[str] = []
        if missing:
            parts.append(f"缺少：{', '.join(missing)}")
        if empty:
            parts.append(f"空文件：{', '.join(empty)}")
        return {
            "id": "web_assets",
            "name": "前端静态资源 web/",
            "status": "FAIL",
            "detail": "；".join(parts),
        }

    return {
        "id": "web_assets",
        "name": "前端静态资源 web/",
        "status": "PASS",
        "detail": "web/index.html、web/styles.css、web/app.js 均就绪且非空",
    }


def _check_projects_writable(repo_root: Path) -> dict[str, Any]:
    projects_dir = repo_root / "projects"
    probe_file = projects_dir / f".doctor_write_probe_{os.getpid()}.tmp"
    try:
        projects_dir.mkdir(parents=True, exist_ok=True)
        probe_file.write_text("ok", encoding="utf-8")
        content = probe_file.read_text(encoding="utf-8")
        if content != "ok":
            raise OSError("write verification mismatch")
    except OSError as exc:
        return {
            "id": "projects_writable",
            "name": "项目持久化目录 projects/ 可写性",
            "status": "FAIL",
            "detail": f"无法写入 projects/ 目录：{exc}",
        }
    finally:
        try:
            probe_file.unlink(missing_ok=True)
        except OSError:
            pass

    return {
        "id": "projects_writable",
        "name": "项目持久化目录 projects/ 可写性",
        "status": "PASS",
        "detail": f"目录 {projects_dir} 创建与写入探针通过",
    }


def _check_local_socket_bind(port: int) -> dict[str, Any]:
    # 1. Verify ephemeral loopback bind capability
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("127.0.0.1", 0))
            ephemeral_port = sock.getsockname()[1]
    except OSError as exc:
        return {
            "id": "local_socket_bind",
            "name": "本地回环 Socket 绑定测试",
            "status": "FAIL",
            "detail": f"无法绑定 127.0.0.1 临时端口：{exc}",
        }

    # 2. Check requested default/target port availability (advisory WARN if busy)
    if port <= 0 or port > 65535:
        return {
            "id": "local_socket_bind",
            "name": "本地回环 Socket 绑定测试",
            "status": "FAIL",
            "detail": f"无效端口号：{port}（有效范围 1–65535）",
        }

    port_busy = False
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as conn_probe:
        conn_probe.settimeout(0.2)
        if conn_probe.connect_ex(("127.0.0.1", port)) == 0:
            port_busy = True

    if not port_busy:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
                probe.bind(("127.0.0.1", port))
        except OSError:
            port_busy = True

    if not port_busy:
        return {
            "id": "local_socket_bind",
            "name": "本地回环 Socket 绑定测试",
            "status": "PASS",
            "detail": f"127.0.0.1 临时端口({ephemeral_port})与目标端口 {port} 均可用",
        }
    return {
        "id": "local_socket_bind",
        "name": "本地回环 Socket 绑定测试",
        "status": "WARN",
        "detail": (
            f"127.0.0.1 临时端口({ephemeral_port})绑定正常，"
            f"但端口 {port} 当前已被占用（start_studio.sh 将自动顺延空闲端口）"
        ),
    }


def _check_offline_fallback_bundle(repo_root: Path) -> dict[str, Any]:
    info = inspect_offline_fallback(repo_root)
    lecture_dir = repo_root / "outputs" / "ai-history-lecture"
    decks_ready = int(info.get("decks_ready") or 0)
    decks_total = int(info.get("decks_total") or 3)

    if info["manifest_exists"]:
        if info["manifest_valid"] and decks_ready == decks_total:
            return {
                "id": "offline_fallback_bundle",
                "name": "离线备用演示包 offline-fallback",
                "status": "PASS",
                "detail": f"offline-fallback/manifest.json 有效，离线备用演示页 {decks_ready}/{decks_total} 已就绪",
            }
        reason = (
            "manifest.json 解析失败"
            if not info["manifest_valid"]
            else f"仅就绪 {decks_ready}/{decks_total} 份离线备用演示页"
        )
        return {
            "id": "offline_fallback_bundle",
            "name": "离线备用演示包 offline-fallback",
            "status": "WARN",
            "detail": f"offline-fallback 离线包不完整：{reason}",
        }

    if info["dir_exists"] or lecture_dir.is_dir():
        return {
            "id": "offline_fallback_bundle",
            "name": "离线备用演示包 offline-fallback",
            "status": "WARN",
            "detail": (
                f"尚未发现 outputs/ai-history-lecture/offline-fallback/manifest.json"
                f"（当前离线备用演示页 {decks_ready}/{decks_total}）"
            ),
        }

    return {
        "id": "offline_fallback_bundle",
        "name": "离线备用演示包 offline-fallback",
        "status": "PASS",
        "detail": "当前工作区未配置可选 offline-fallback 目录（隔离测试环境已跳过）",
    }


def run_doctor(repo_root: Path, port: int = 8765) -> dict[str, Any]:
    """Run all 8 self-diagnostic checks and return structured report."""
    root = repo_root.resolve()
    checks = [
        _check_python_runtime(),
        _check_roles_and_manifest(root),
        _check_manuscripts_and_budget(root),
        _check_sources_manifest(root),
        _check_web_assets(root),
        _check_projects_writable(root),
        _check_local_socket_bind(port),
        _check_offline_fallback_bundle(root),
    ]

    passed = sum(1 for c in checks if c["status"] == "PASS")
    warned = sum(1 for c in checks if c["status"] == "WARN")
    failed = sum(1 for c in checks if c["status"] == "FAIL")

    if failed > 0:
        overall = "FAIL"
    elif warned > 0:
        overall = "WARN"
    else:
        overall = "PASS"

    return {
        "status": overall,
        "version": __version__,
        "repo_root": str(root),
        "port": port,
        "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "summary": {
            "total": len(checks),
            "passed": passed,
            "warned": warned,
            "failed": failed,
        },
        "checks": checks,
    }


def format_doctor_report(report: dict[str, Any]) -> str:
    """Format doctor report into a crisp human-readable terminal checklist."""
    lines = [
        f"Report Paper Studio v{report['version']} Doctor · {report['status']}",
        f"Repo Root: {report['repo_root']} (target port: {report['port']})",
        "-" * 72,
    ]
    for item in report["checks"]:
        tag = f"[{item['status']}]"
        lines.append(f"{tag:<7} {item['name']} — {item['detail']}")
    summary = report["summary"]
    lines.append("-" * 72)
    lines.append(
        f"Summary: {summary['passed']}/{summary['total']} PASS, "
        f"{summary['warned']} WARN, {summary['failed']} FAIL -> Overall: {report['status']}"
    )
    return "\n".join(lines)
