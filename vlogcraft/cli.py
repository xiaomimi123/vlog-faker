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
from vlogcraft.ui.server import run_server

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

    args = parser.parse_args()
    args.func(args)

if __name__ == "__main__":
    main()
