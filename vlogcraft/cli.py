#!/usr/bin/env python3
import argparse
import json
import sys
from pathlib import Path

# Add project root to sys.path
root_dir = Path(__file__).resolve().parent.parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

from vlogcraft.collect.importer import batch_import_directory, import_reference_video
from vlogcraft.collect.probe import probe_file
from vlogcraft.replicate.shot_detector import detect_shots
from vlogcraft.replicate.audio_analyzer import analyze_audio
from vlogcraft.replicate.aggregator import aggregate_blogger_style
from vlogcraft.edit.analyze.material_analyzer import analyze_materials
from vlogcraft.edit.analyze.content_indexer import index_batch_content
from vlogcraft.edit.plan.planner import plan_timeline
from vlogcraft.edit.plan.script_planner import build_timeline_from_script
from vlogcraft.edit.render.ffmpeg_renderer import render_timeline
from vlogcraft.edit.export.jianying_exporter import export_to_jianying_draft
from vlogcraft.templates.manager import list_templates, get_template, save_template
from vlogcraft.eval.fidelity import evaluate_fidelity
from vlogcraft.eval.qa_gate import run_project_qa_gate
from vlogcraft.clean import clean_workspace_caches
from vlogcraft.ui.lexicon_audio_service import get_global_lexicon, save_global_lexicon
from vlogcraft.ui.publish_tracker_service import get_publish_analytics_board
from vlogcraft.ui.server import run_server
from vlogcraft.ui.studio_service import (
    export_project_short_clip_bundle,
    recommend_project_shorts_bundle,
    sync_project_sku_to_effects,
    sync_project_sku_to_publish_copy,
)
from vlogcraft.ui.vault_service import save_vault_item, search_material_vault

def cmd_collect(args):
    if args.action == "ref":
        src = Path(args.source)
        if src.is_dir():
            res = batch_import_directory(src, args.blogger)
            print(f"Successfully imported {len(res)} reference videos for blogger '{args.blogger}'")
        elif src.is_file():
            res = import_reference_video(src, args.blogger)
            print(f"Successfully imported video '{src.name}' for blogger '{args.blogger}'")
        else:
            print(f"Error: {src} is neither a file nor a directory")
    elif args.action == "materials":
        src = Path(args.source)
        dest = Path("library/materials") / args.batch
        dest.mkdir(parents=True, exist_ok=True)
        # copy or link
        video_exts = {".mp4", ".mov", ".mkv", ".m4v"}
        count = 0
        for item in src.glob("*"):
            if item.suffix.lower() in video_exts:
                target = dest / item.name
                if not target.exists():
                    target.hardlink_to(item)
                count += 1
        print(f"Imported {count} raw material clips to library/materials/{args.batch}")

def cmd_replicate(args):
    if args.action == "analyze":
        shots = detect_shots(args.video)
        print(f"Detected {len(shots['shots'])} shots. Mean shot duration: {shots['stats']['mean']}s (P50: {shots['stats']['p50']}s)")
        if args.out:
            out_p = Path(args.out)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            with open(out_p, "w", encoding="utf-8") as f:
                json.dump(shots, f, ensure_ascii=False, indent=2)
            print(f"Saved shot analysis to {out_p}")
    elif args.action == "build":
        # Search videos in library/references/<blogger> or custom dir
        blogger_dir = Path("library/references") / args.blogger
        if args.dir:
            ref_dir = Path(args.dir)
        elif blogger_dir.is_dir():
            ref_dir = blogger_dir
        else:
            ref_dir = None

        if not ref_dir or not ref_dir.exists():
            print(f"Error: could not find reference videos for '{args.blogger}'")
            return

        videos = []
        video_exts = {".mp4", ".mov", ".mkv"}
        for item in ref_dir.rglob("*"):
            if item.is_file() and item.suffix.lower() in video_exts:
                videos.append(item)

        if not videos:
            print(f"No video files found under {ref_dir}")
            return

        print(f"Aggregating {len(videos)} videos for blogger '{args.blogger}'...")
        out_tpl_dir = Path("library/templates") / (args.name or args.blogger) / "v1"
        res = aggregate_blogger_style(videos, args.blogger, name=args.name, output_dir=out_tpl_dir)
        print(f"Success! Style template generated at: {out_tpl_dir / 'style.json'}")
        print(f"Breakdown report generated at: {out_tpl_dir / 'report.md'}")

def cmd_edit(args):
    if args.action == "analyze":
        batch_dir = Path("library/materials") / args.batch
        out_f = batch_dir / "analysis.json"
        res = analyze_materials(batch_dir, output_file=out_f)
        print(f"Analyzed {len(res)} materials. Output saved to: {out_f}")
    elif args.action == "index":
        batch_dir = Path("library/materials") / args.batch
        res = index_batch_content(batch_dir)
        print(f"Indexed {res['count']} clips -> {res['transcripts_md']} & {len(res['sheets'])} contact sheets")
    elif args.action == "plan":
        tpl_data = get_template(args.template)
        out_proj = Path("output") / (args.project or f"project_{args.batch or 'script'}")
        out_proj.mkdir(parents=True, exist_ok=True)
        out_timeline = out_proj / "timeline.json"

        if getattr(args, "script", None):
            timeline = build_timeline_from_script(
                args.script,
                tpl_data,
                bgm_file=args.bgm,
                seed=args.seed or 42
            )
        else:
            batch_dir = Path("library/materials") / args.batch
            analysis_file = batch_dir / "analysis.json"
            if not analysis_file.is_file():
                print(f"Analysis cache not found. Running material analysis first...")
                analyze_materials(batch_dir, output_file=analysis_file)

            timeline = plan_timeline(
                tpl_data,
                analysis_file,
                target_duration=args.duration,
                bgm_file=args.bgm,
                seed=args.seed or 42,
                mode=args.mode
            )
        with open(out_timeline, "w", encoding="utf-8") as f:
            json.dump(timeline, f, ensure_ascii=False, indent=2)
        print(f"Timeline planned successfully! Generated {len(timeline['tracks']['video'])} shots ({timeline['duration']}s)")
        print(f"Saved to: {out_timeline}")
    elif args.action == "render":
        tl_arg = args.timeline or getattr(args, "timeline_opt", None)
        if not tl_arg:
            print("Error: timeline JSON path required for render")
            return
        tl_path = Path(tl_arg)
        out_mp4 = Path(args.out) if args.out else tl_path.parent / "final.mp4"
        print(f"Rendering timeline {tl_path} -> {out_mp4} (preview={args.preview})...")
        res = render_timeline(tl_path, out_mp4, preview=args.preview)
        print(f"Render completed successfully! Output: {res['output_file']} ({res['duration']:.2f}s, {res['width']}x{res['height']})")
    elif args.action == "export-jianying":
        tl_arg = args.timeline or getattr(args, "timeline_opt", None)
        if not tl_arg:
            print("Error: timeline JSON path required for export-jianying")
            return
        tl_path = Path(tl_arg)
        draft_dir = export_to_jianying_draft(tl_path, draft_name=args.project)
        print(f"JianYing draft exported successfully to: {draft_dir}")

def cmd_eval(args):
    tpl_data = get_template(args.template)
    out_rep = Path(args.out) if args.out else Path(args.video).parent / "eval_report.md"
    res = evaluate_fidelity(args.video, tpl_data, output_report=out_rep)
    print(f"Evaluation finished: Score {res['score']}/100 [{res['status']}]. Report written to: {out_rep}")

def cmd_template(args):
    if args.action == "list":
        tpls = list_templates()
        if not tpls:
            print("No templates found in library/templates.")
            return
        print(f"{'NAME':<20} {'VERSION':<10} {'ASPECT':<10} {'DESCRIPTION'}")
        print("-" * 60)
        for t in tpls:
            print(f"{t['name']:<20} {t['version']:<10} {t.get('aspect', '9:16'):<10} {t.get('description', '')}")

def cmd_ui(args):
    run_server(port=args.port)


def cmd_qa(args):
    res = run_project_qa_gate(Path.cwd(), args.project, fast=args.fast)
    status_str = "PASS" if res["passed"] else "WARN"
    print(f"=== VlogCraft QA Gate [{status_str} · {res['score']}/100] : {res['project_id']} ===")
    print(f"Video: {res['video_rel']}")
    for c in res["checks"]:
        mark = "[OK]  " if c["ok"] else "[FAIL]"
        print(f"  {mark} {c['label']}: {c['value']}")


def cmd_clean(args):
    res = clean_workspace_caches(Path.cwd(), keep_recent=args.keep_recent, dry_run=args.dry_run)
    mode_lbl = "DRY-RUN (未删除文件)" if res["dry_run"] else "CLEANED (已释放空间)"
    print(f"=== VlogCraft Cache Cleaner [{mode_lbl}] ===")
    print(f"保留最近活跃项目 ({res['keep_recent']}): {', '.join(res['kept_recent_projects']) or '无'}")
    print(f"可释放/已释放总计: {res['reclaimed_gb']} GB ({res['file_count']} 个中间缓存文件)")
    for row in res["by_project"]:
        print(f"  - {row['project']}: {row['size_gb']} GB ({row['files']} files)")


def cmd_lexicon(args):
    lex = get_global_lexicon(Path.cwd())
    if args.action == "list":
        print(f"Global Lexicon: {len(lex['corrections'])} corrections, {len(lex['protected_words'])} protected words")
        for c in lex["corrections"][:30]:
            print(f"  [{c.get('category', 'general')}] {c['wrong']} -> {c['right']}")
    elif args.action == "add":
        if not args.wrong or not args.right:
            raise SystemExit("Usage: vlogcraft lexicon add <wrong> <right> [--cat coffee|food|vlog|general]")
        corrs = [x for x in lex["corrections"] if x.get("wrong") != args.wrong]
        corrs.insert(0, {"wrong": args.wrong, "right": args.right, "category": args.cat})
        save_global_lexicon(Path.cwd(), {"corrections": corrs})
        print(f"Added correction: {args.wrong} -> {args.right} [{args.cat}]")
    elif args.action == "protect":
        if not args.wrong:
            raise SystemExit("Usage: vlogcraft lexicon protect <word>")
        pws = list(lex["protected_words"])
        if args.wrong not in pws:
            pws.insert(0, args.wrong)
        save_global_lexicon(Path.cwd(), {"protected_words": pws})
        print(f"Protected zero-split word: {args.wrong}")


def cmd_vault(args):
    if args.action == "search":
        res = search_material_vault(Path.cwd(), query=args.query or "", category=args.cat, tag=args.tag or "", limit=args.limit)
        print(f"Vault matched {res['summary']['matched_count']} / {res['summary']['total_clips']} clips:")
        for it in res["items"]:
            snippet = (it.get("full_text") or it.get("note") or "")[:46]
            print(f"  - {it['rel_path']} ({it['duration']}s) | {snippet}")
    elif args.action == "tag":
        if not args.query:
            raise SystemExit("Usage: vlogcraft vault tag <rel_path> --tag <tags> [--fav]")
        save_vault_item(Path.cwd(), {"rel_path": args.query, "favorite": bool(args.fav), "tags": args.tag or ""})
        print(f"Updated vault metadata for: {args.query}")


def cmd_sku(args):
    if args.action == "sync":
        r_eff = sync_project_sku_to_effects(Path.cwd(), args.project)
        print(f"SKU synced to effects: {r_eff['synced_effects']} effects across {len(r_eff['updated_beats'])} beats")
        try:
            sync_project_sku_to_publish_copy(Path.cwd(), args.project)
            print("SKU ranking synced to 3-platform publish copy.")
        except Exception as exc:
            print(f"Skipped publish copy sync: {exc}")


def cmd_shorts(args):
    rec = recommend_project_shorts_bundle(Path.cwd(), args.project)
    props = rec.get("proposals") or []
    if args.action == "recommend":
        print(f"Recommended {len(props)} shorts for {args.project} ({rec['duration']}s):")
        for p in props:
            print(f"  - {p['title']}: {p['start_s']}s - {p['end_s']}s ({p['reason']})")
    elif args.action == "auto":
        for p in props[: max(1, int(args.top))]:
            out = export_project_short_clip_bundle(Path.cwd(), args.project, p)
            print(f"Exported short: {out['rel_path']} ({out['duration']}s, {out['size_mb']} MB)")


def cmd_publish(args):
    board = get_publish_analytics_board(Path.cwd())
    print(board["insights_prompt"])

def main():
    parser = argparse.ArgumentParser(prog="vlogcraft", description="Vlog Style Replicator & Automated Editor")
    subparsers = parser.add_subparsers(dest="subcommand", required=True)

    # 1. Collect
    p_collect = subparsers.add_parser("collect", help="Import reference videos or user materials")
    p_collect.add_argument("action", choices=["ref", "materials"])
    p_collect.add_argument("source", help="Source file or directory")
    p_collect.add_argument("--blogger", help="Blogger identifier")
    p_collect.add_argument("--batch", help="Batch identifier for materials")
    p_collect.set_defaults(func=cmd_collect)

    # 2. Replicate
    p_replicate = subparsers.add_parser("replicate", help="Style decomposition and aggregation")
    p_replicate.add_argument("action", choices=["analyze", "build"])
    p_replicate.add_argument("--video", help="Single video path for analyze")
    p_replicate.add_argument("--blogger", help="Blogger id for build")
    p_replicate.add_argument("--name", help="Template name")
    p_replicate.add_argument("--dir", help="Custom reference directory")
    p_replicate.add_argument("--out", help="Output file path")
    p_replicate.set_defaults(func=cmd_replicate)

    # 3. Edit
    p_edit = subparsers.add_parser("edit", help="Automated editing pipeline")
    p_edit.add_argument("action", choices=["analyze", "index", "plan", "render", "export-jianying"])
    p_edit.add_argument("--batch", help="Material batch name")
    p_edit.add_argument("--template", help="Style template ID or name")
    p_edit.add_argument("--project", help="Project name")
    p_edit.add_argument("--duration", type=float, help="Target total duration in seconds")
    p_edit.add_argument("--bgm", help="Path to BGM audio file")
    p_edit.add_argument("--seed", type=int, default=42, help="Random seed")
    p_edit.add_argument("--mode", choices=["shuffle", "chronological"], default="shuffle", help="Timeline planning mode")
    p_edit.add_argument("--script", help="Curated story_script.json path for narrative-driven editing")
    p_edit.add_argument("timeline", nargs="?", help="Timeline JSON path for render")
    p_edit.add_argument("--timeline", dest="timeline_opt", help="Timeline JSON path for render (option)")
    p_edit.add_argument("--out", help="Output MP4 path")
    p_edit.add_argument("--preview", action="store_true", help="Low resolution preview mode")
    p_edit.set_defaults(func=cmd_edit)

    # 4. Eval
    p_eval = subparsers.add_parser("eval", help="Fidelity evaluation")
    p_eval.add_argument("video", help="Rendered video MP4 path")
    p_eval.add_argument("--template", required=True, help="Template ID")
    p_eval.add_argument("--out", help="Output report markdown path")
    p_eval.set_defaults(func=cmd_eval)

    # 5. Template
    p_template = subparsers.add_parser("template", help="Manage templates")
    p_template.add_argument("action", choices=["list"])
    p_template.set_defaults(func=cmd_template)

    # 6. UI
    p_ui = subparsers.add_parser("ui", help="Launch web visual dashboard")
    p_ui.add_argument("--port", type=int, default=8765, help="Web server port (default 8765)")
    p_ui.set_defaults(func=cmd_ui)

    # 7. QA Gate
    p_qa = subparsers.add_parser("qa", help="Run 8-dimension quantitative QA gate on a project")
    p_qa.add_argument("project", help="Project ID under output/<project>")
    p_qa.add_argument("--fast", action="store_true", help="Skip full-file loudnorm & framemd5 decode")
    p_qa.set_defaults(func=cmd_qa)

    # 8. Cache Cleaner
    p_clean = subparsers.add_parser("clean", help="Safely clean regenerable intermediate render caches")
    p_clean.add_argument("--keep-recent", type=int, default=2, help="Number of newest projects to keep fully cached")
    p_clean.add_argument("--dry-run", action="store_true", help="Preview reclaimable space without deleting")
    p_clean.set_defaults(func=cmd_clean)

    # 9. Agent Self-Driven Lexicon
    p_lex = subparsers.add_parser("lexicon", help="Agent-maintained global homophone & zero-split lexicon")
    p_lex.add_argument("action", choices=["list", "add", "protect"])
    p_lex.add_argument("wrong", nargs="?", help="Misrecognized word (or word to protect)")
    p_lex.add_argument("right", nargs="?", help="Correct spelling")
    p_lex.add_argument("--cat", default="coffee", choices=["coffee", "food", "vlog", "general"])
    p_lex.set_defaults(func=cmd_lexicon)

    # 10. Agent Cross-Batch Vault Search
    p_vault = subparsers.add_parser("vault", help="Agent cross-batch B-Roll & transcript search")
    p_vault.add_argument("action", choices=["search", "tag"])
    p_vault.add_argument("query", nargs="?", default="", help="Search keyword or rel_path for tag")
    p_vault.add_argument("--cat", default="all", choices=["all", "dialogue", "broll", "reaction", "favorite"])
    p_vault.add_argument("--tag", default="", help="Tag filter or comma-separated tags")
    p_vault.add_argument("--fav", action="store_true", help="Bookmark clip as favorite B-Roll/reaction")
    p_vault.add_argument("--limit", type=int, default=20)
    p_vault.set_defaults(func=cmd_vault)

    # 11. Agent SKU Single-Source Sync
    p_sku = subparsers.add_parser("sku", help="Agent single-source SKU sheet sync to effects & publish copy")
    p_sku.add_argument("action", choices=["sync"])
    p_sku.add_argument("project", help="Project ID under output/<project>")
    p_sku.set_defaults(func=cmd_sku)

    # 12. Agent Highlight Shorts Auto-Clipper
    p_shorts = subparsers.add_parser("shorts", help="Agent automatic highlight short clipper")
    p_shorts.add_argument("action", choices=["recommend", "auto"])
    p_shorts.add_argument("project", help="Project ID under output/<project>")
    p_shorts.add_argument("--top", type=int, default=3, help="Number of highlight shorts to auto-export")
    p_shorts.set_defaults(func=cmd_shorts)

    # 13. Agent Publish Analytics Insights
    p_pub = subparsers.add_parser("publish", help="Print publish tracker & top-hook insights for AI Director")
    p_pub.add_argument("action", choices=["report"])
    p_pub.set_defaults(func=cmd_publish)

    args = parser.parse_args()
    args.func(args)

if __name__ == "__main__":
    main()
