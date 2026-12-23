"""Command-line entrypoint for Report Paper Studio (`python3 -m report_paper`)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from report_paper import __version__
from report_paper.audit_engine import run_full_audit
from report_paper.doctor import format_doctor_report, run_doctor
from report_paper.exporter import (
    export_delivery_zip,
    export_handout_html,
    export_offline_presenter_html,
    export_presenter_bundle,
)
from report_paper.pipeline import generate_project
from report_paper.pm_report import build_pm_report, format_pm_report
from report_paper.server import create_server
from report_paper.text_master_linter import ALLOWED_LINT_MODES, format_lint_report, lint_file
from report_paper.verify_all import format_verify_all_report, run_verify_all


def detect_repo_root(explicit: str | None = None) -> Path:
    """Resolve explicit `--repo-root` or locate repository root automatically."""
    if explicit:
        return Path(explicit).expanduser().resolve()

    cwd = Path.cwd().resolve()
    for base in (cwd, *cwd.parents):
        if (base / "pyproject.toml").is_file() or (base / ".git").exists():
            return base

    pkg_dir = Path(__file__).resolve()
    for base in pkg_dir.parents:
        if (base / "pyproject.toml").is_file() or (base / ".git").exists():
            return base
    return cwd


def _cmd_serve(args: argparse.Namespace) -> int:
    repo_root = detect_repo_root(args.repo_root)
    server = create_server(args.host, args.port, repo_root)
    bound_host, bound_port = server.server_address[:2]
    print(
        f"Report Paper Studio v{__version__} listening on http://{bound_host}:{bound_port} "
        f"(repo_root={repo_root})",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Report Paper Studio server...", flush=True)
    finally:
        server.server_close()
    return 0


def _cmd_audit(args: argparse.Namespace) -> int:
    repo_root = detect_repo_root(args.repo_root)
    report = run_full_audit(repo_root)
    if args.format == "summary":
        budget = report["budget"]
        sources = report["sources"]
        print(f"Report Paper Studio Audit @ {report['timestamp']}")
        print(f"Overall: {report['overall']}")
        print(
            f"Budget:  {budget['status']} "
            f"({budget['computed_minutes']}/{budget['target_minutes']} min, {len(budget['sections'])} sections)"
        )
        print(
            f"Sources: total={sources['total']}, verified={sources['verified']}, "
            f"pending={sources['pending']}, errors={sources['errors']}"
        )
        print(f"Rehearsal cases: {report['rehearsal_count']}")
        quality = report.get("quality_score")
        if isinstance(quality, dict):
            print(f"Quality: {quality['summary']}")
    else:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def _cmd_generate(args: argparse.Namespace) -> int:
    repo_root = detect_repo_root(args.repo_root)
    payload = {
        "title": args.title,
        "audience": args.audience,
        "duration_minutes": args.duration,
        "tone": args.tone,
        "core_thesis": args.core_thesis,
        "key_cases": args.cases or [],
    }
    try:
        project = generate_project(repo_root, payload)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    summary = {
        "status": "created",
        "slug": project["slug"],
        "title": project["inputs"]["title"],
        "duration_minutes": project["inputs"]["duration_minutes"],
        "computed_minutes": project["stages"]["quality_gate"]["computed_minutes"],
        "budget_status": project["stages"]["quality_gate"]["budget_status"],
        "artifacts": project["artifacts"],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def _cmd_pm_report(args: argparse.Namespace) -> int:
    repo_root = detect_repo_root(args.repo_root)
    report = build_pm_report(repo_root)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(format_pm_report(report))
    return 0


def _resolve_export_target(repo_root: Path, explicit_out: str | None, default_filename: str) -> Path:
    if explicit_out is None:
        return (
            repo_root / "outputs" / "ai-history-lecture" / "exports" / default_filename
        ).resolve()
    candidate = Path(explicit_out)
    return candidate.resolve() if candidate.is_absolute() else (repo_root / candidate).resolve()


def _format_saved_rel(repo_root: Path, target: Path) -> str:
    try:
        return target.relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        return str(target)


def _cmd_export(args: argparse.Namespace) -> int:
    repo_root = detect_repo_root(args.repo_root)
    fmt = getattr(args, "format", "markdown")
    try:
        if fmt == "html":
            bundle = export_offline_presenter_html(
                repo_root,
                manuscript_id=args.manuscript,
                target_minutes=args.target_minutes,
            )
            target = _resolve_export_target(repo_root, args.out, bundle["filename"])
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(bundle["html"], encoding="utf-8")
            bundle["out_path"] = _format_saved_rel(repo_root, target)
            bundle["bytes_written"] = bundle["bytes"]
        elif fmt == "handout":
            bundle = export_handout_html(
                repo_root,
                manuscript_id=args.manuscript,
            )
            target = _resolve_export_target(repo_root, args.out, bundle["filename"])
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(bundle["html"], encoding="utf-8")
            summary = {
                "status": "exported",
                "format": bundle["format"],
                "filename": bundle["filename"],
                "manuscript_id": bundle["manuscript_id"],
                "manuscript_path": bundle["manuscript_path"],
                "out_path": _format_saved_rel(repo_root, target),
                "bytes_written": bundle["bytes"],
                "section_count": bundle["section_count"],
                "citation_count": bundle["citation_count"],
                "inline_ref_count": bundle["inline_ref_count"],
            }
            print(json.dumps(summary, ensure_ascii=False, indent=2))
            return 0
        elif fmt == "zip":
            bundle = export_delivery_zip(
                repo_root,
                manuscript_id=args.manuscript,
            )
            target = _resolve_export_target(repo_root, args.out, bundle["filename"])
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(bundle["zip_bytes"])
            summary = {
                "status": "exported",
                "format": bundle["format"],
                "filename": bundle["filename"],
                "manuscript_id": bundle["manuscript_id"],
                "manuscript_path": bundle["manuscript_path"],
                "out_path": _format_saved_rel(repo_root, target),
                "bytes_written": bundle["bytes"],
                "file_count": bundle["file_count"],
                "entries": bundle["entries"],
            }
            print(json.dumps(summary, ensure_ascii=False, indent=2))
            return 0
        else:
            bundle = export_presenter_bundle(
                repo_root,
                manuscript=args.manuscript,
                out_path=args.out,
                target_minutes=args.target_minutes,
            )
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    summary = {
        "status": "exported",
        "format": bundle["format"],
        "manuscript_id": bundle["manuscript_id"],
        "manuscript_path": bundle["manuscript_path"],
        "out_path": bundle["out_path"],
        "bytes_written": bundle["bytes_written"],
        "slide_count": bundle["slide_count"],
        "speaker_note_count": bundle["speaker_note_count"],
        "budget_summary": bundle["budget_summary"],
        "provenance_summary": {
            "total": bundle["provenance_summary"]["total"],
            "verified": bundle["provenance_summary"]["verified"],
            "pending": bundle["provenance_summary"]["pending"],
            "errors": bundle["provenance_summary"]["errors"],
        },
    }
    if "filename" in bundle:
        summary["filename"] = bundle["filename"]
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def _cmd_doctor(args: argparse.Namespace) -> int:
    repo_root = detect_repo_root(args.repo_root)
    report = run_doctor(repo_root, port=args.port)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(format_doctor_report(report))
    return 0 if report["status"] in {"PASS", "WARN"} else 1


def _cmd_lint(args: argparse.Namespace) -> int:
    repo_root = detect_repo_root(args.repo_root)
    candidate = Path(args.file).expanduser()
    if not candidate.is_file():
        alt = (repo_root / args.file).resolve()
        if alt.is_file():
            candidate = alt
    try:
        report = lint_file(candidate, mode=args.mode)
    except (FileNotFoundError, ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(format_lint_report(report))
    return 0


def _cmd_verify_all(args: argparse.Namespace) -> int:
    repo_root = detect_repo_root(args.repo_root)
    report = run_verify_all(repo_root, port=args.port)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(format_verify_all_report(report))
    return 0 if report["overall"] in {"PASS", "WARN"} else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="report_paper",
        description="讲座报告书写助手 (Report Paper Studio) CLI",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    serve_p = subparsers.add_parser("serve", help="启动本地 HTTP REST API 与前端静态服务")
    serve_p.add_argument("--host", default="127.0.0.1", help="监听主机地址（默认 127.0.0.1）")
    serve_p.add_argument("--port", type=int, default=8765, help="监听端口（默认 8765）")
    serve_p.add_argument("--repo-root", default=None, help="仓库根目录路径（默认自动检测）")
    serve_p.set_defaults(func=_cmd_serve)

    audit_p = subparsers.add_parser("audit", help="运行预算、来源与现场演练综合审计")
    audit_p.add_argument("--repo-root", default=None, help="仓库根目录路径（默认自动检测）")
    audit_p.add_argument(
        "--format",
        choices=("json", "summary"),
        default="json",
        help="输出格式（json 或 summary，默认 json）",
    )
    audit_p.set_defaults(func=_cmd_audit)

    gen_p = subparsers.add_parser("generate", help="通过 6 阶段流水线生成新讲座蓝图与小样包")
    gen_p.add_argument("--title", required=True, help="讲座标题")
    gen_p.add_argument("--audience", default="一线教师与教研团队", help="目标受众")
    gen_p.add_argument("--duration", type=int, default=90, help="目标时长（分钟，默认 90）")
    gen_p.add_argument("--tone", default="沉稳务实、可朗读的教研口语体", help="语体风格")
    gen_p.add_argument("--core-thesis", default="", help="核心立意（可选）")
    gen_p.add_argument(
        "--cases",
        nargs="*",
        default=[],
        help="核心案例列表（可传多个参数）",
    )
    gen_p.add_argument("--repo-root", default=None, help="仓库根目录路径（默认自动检测）")
    gen_p.set_defaults(func=_cmd_generate)

    exp_p = subparsers.add_parser(
        "export",
        help="导出离线演讲交付包（Marp Markdown / 零依赖 HTML 演讲台 / 打印版讲义 / 完整 ZIP 总包）",
    )
    exp_p.add_argument(
        "--manuscript",
        default=None,
        help="讲稿文件路径或 ID（默认取主讲稿 outputs/ai-history-lecture/讲座成稿.md）",
    )
    exp_p.add_argument(
        "--format",
        choices=("markdown", "html", "handout", "zip"),
        default="markdown",
        help="导出格式（markdown / html / handout / zip，默认 markdown）",
    )
    exp_p.add_argument(
        "--out",
        default=None,
        help="输出文件路径（默认按格式写入 outputs/ai-history-lecture/exports/）",
    )
    exp_p.add_argument(
        "--target-minutes",
        type=int,
        default=150,
        help="目标时长（分钟，默认 150）",
    )
    exp_p.add_argument("--repo-root", default=None, help="仓库根目录路径（默认自动检测）")
    exp_p.set_defaults(func=_cmd_export)

    doc_p = subparsers.add_parser("doctor", help="运行工作台自检（环境、角色、讲稿、来源、前端、端口与离线包）")
    doc_p.add_argument("--json", action="store_true", help="以 JSON 格式输出自检结果")
    doc_p.add_argument("--port", type=int, default=8765, help="目标本地监听端口（默认 8765）")
    doc_p.add_argument("--repo-root", default=None, help="仓库根目录路径（默认自动检测）")
    doc_p.set_defaults(func=_cmd_doctor)

    pm_p = subparsers.add_parser("pm-report", help="生成写作产品经理四段式汇报（What / Gut / So What / Now What）")
    pm_p.add_argument("--json", action="store_true", help="以 JSON 格式输出汇报数据")
    pm_p.add_argument("--repo-root", default=None, help="仓库根目录路径（默认自动检测）")
    pm_p.set_defaults(func=_cmd_pm_report)

    lint_p = subparsers.add_parser("lint", help="运行文本大师 (Role 5) 语体、AI 套话与断句节奏体检")
    lint_p.add_argument("--file", required=True, help="待体检的讲稿或文章路径")
    lint_p.add_argument(
        "--mode",
        choices=ALLOWED_LINT_MODES,
        default="lecture_spoken",
        help="体检模式（lecture_spoken 或 academic_paper，默认 lecture_spoken）",
    )
    lint_p.add_argument("--json", action="store_true", help="以 JSON 格式输出体检结果")
    lint_p.add_argument("--repo-root", default=None, help="仓库根目录路径（默认自动检测）")
    lint_p.set_defaults(func=_cmd_lint)

    verify_p = subparsers.add_parser("verify-all", help="运行 v1.0.0 平台全链路就绪度聚合核验")
    verify_p.add_argument("--json", action="store_true", help="以 JSON 格式输出核验结果")
    verify_p.add_argument("--port", type=int, default=8765, help="目标本地监听端口（默认 8765）")
    verify_p.add_argument("--repo-root", default=None, help="仓库根目录路径（默认自动检测）")
    verify_p.set_defaults(func=_cmd_verify_all)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))
