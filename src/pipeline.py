"""Public CLI. Fast offline paths must stay free of third-party imports."""

from __future__ import annotations

import argparse
import sys
import time
import webbrowser
from contextlib import ExitStack
from functools import cache
from pathlib import Path
from urllib.parse import urlsplit

from . import __version__, icourse_api
from .batch import run_batch
from .common import DigestError, fingerprint, log, public_error, slug
from .config import Config, load_config
from .doctor import diagnose
from .download import MEDIA_EXTENSIONS
from .jobs import Options, Runner, Source, course_root, demo, job_lock, migrate_v1, render
from .library import build_library
from .transcript import SUBTITLES


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="pipeline-digest",
        description="Turn recordings and captions into searchable offline notes. 音视频与字幕转离线笔记。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Examples
  pipeline-digest --demo --open
  pipeline-digest recording.mp4 --captions slides.vtt --open
  pipeline-digest talk.mp3 --language en --mode local
  pipeline-digest lesson.srt --output-language zh
  pipeline-digest --library output --open

The new command defaults to speech detection and English notes. The v2 alias
fudan-digest and python -m src.pipeline keep the Chinese defaults.
Local excerpts are the default. --mode ai sends text to the configured cloud service.
默认本机摘录。--mode ai 会把转写和笔记发送给云端服务。

Questions and collaboration  https://github.com/yokipan77-gif/pipeline-digest/discussions
Report an issue               https://github.com/yokipan77-gif/pipeline-digest/issues/new/choose""",
    )
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    ap.add_argument(
        "source", nargs="?", help="File, folder or direct HTTPS media URL · 文件、文件夹或直链"
    )
    entry = ap.add_mutually_exclusive_group()
    entry.add_argument("--demo", action="store_true", help="Offline fictional lesson · 离线示例")
    entry.add_argument("--doctor", action="store_true", help="Check the environment locally · 环境检查")
    entry.add_argument(
        "--input", type=Path, metavar="FILE", help="Media, SRT, WebVTT or transcript JSON · 本地文件"
    )
    entry.add_argument("--folder", type=Path, help="Process files in one folder · 批处理本层文件")
    entry.add_argument("--url", metavar="HTTPS", help="Direct HTTPS media link · 音视频直链")
    entry.add_argument(
        "--resume", type=Path, metavar="DIR", help="Resume from a transcript or audio track · 续跑"
    )
    entry.add_argument(
        "--render", type=Path, metavar="DIR", help="Refresh existing HTML and Markdown · 重新排版"
    )
    entry.add_argument(
        "--migrate", type=Path, metavar="V1_DIR", help="Copy and convert v1 notes · 升级旧笔记"
    )
    entry.add_argument(
        "--library", type=Path, metavar="DIR", help="Build a full-text search page · 跨课检索"
    )
    entry.add_argument("--course-id", help="Fudan icourse only · 复旦课程 ID")
    ap.add_argument(
        "--captions",
        type=Path,
        metavar="FILE",
        help="Pair media with synced SRT, VTT or transcript JSON and skip ASR · 配套字幕，跳过语音识别",
    )
    ap.add_argument("--limit", type=int, help="First N items in a batch · 批量上限")
    ap.add_argument("--config", type=Path, help="Configuration file · 配置文件")
    ap.add_argument("--output-dir", type=Path, help="Output root · 输出目录")
    ap.add_argument("--title", help="Title for one input · 标题")
    ap.add_argument(
        "--output-language", choices=("zh", "en"), help="Report and AI note language · 笔记语言"
    )
    ap.add_argument(
        "--mode",
        choices=["extractive", "transcript", "local", "ai"],
        help="Excerpts, transcript, local model or cloud model · 摘录、转写、本机或云端模型",
    )
    ap.add_argument("--llm-model", help="Chat model · 聊天模型名称")
    ap.add_argument("--workers", type=int, help="Concurrent summaries, 1–8 · 并行总结数")
    ap.add_argument(
        "--audio-format", choices=["opus", "wav"], default="opus", help="Audio track · 音轨格式"
    )
    ap.add_argument("--keep-video", action="store_true", help="Keep downloaded media · 保留下载原件")
    ap.add_argument(
        "--force-from",
        choices=["download", "transcribe", "summary"],
        help="Rerun a stage · 重做指定步骤",
    )
    ap.add_argument("--open", action="store_true", help="Open the result in a browser · 打开结果")
    speech = ap.add_argument_group("Local speech recognition · 本机转写")
    speech.add_argument("--language", help="Spoken language, e.g. auto, en, zh · 语音识别语种")
    speech.add_argument("--device", choices=["auto", "cuda", "cpu"], help="Whisper device · 推理设备")
    speech.add_argument("--model", help="Whisper model name or directory · 型号或模型目录")
    speech.add_argument("--compute-type", help="Precision, e.g. float16, int8 · 精度")
    speech.add_argument("--batch-size", type=int, help="Whisper batch size · 转写批次大小")
    speech.add_argument("--hotwords", help="Vocabulary hints · 术语提示")
    speech.add_argument(
        "--word-timestamps",
        action="store_true",
        default=None,
        help="Refine caption boundaries · 词级对齐",
    )
    speech.add_argument(
        "--local-files-only",
        action="store_true",
        default=None,
        help="Disable model downloads · 仅用已有模型",
    )
    adapter = ap.add_argument_group(
        "Optional integration · 复旦 icourse",
        "Pass an authorized livingroom URL as the source, or use --course-id with one option below.",
    )
    course = adapter.add_mutually_exclusive_group()
    course.add_argument("--sub-id", help="One lesson · 单节 ID")
    course.add_argument("--all", action="store_true", help="Available recordings · 整门课录像")
    course.add_argument("--list", action="store_true", help="List available lessons · 查看目录")
    adapter.add_argument("--tenant-code", help="Tenant code · 租户，默认 222")
    adapter.add_argument(
        "--browser",
        choices=["chrome", "msedge", "chromium"],
        help="Dedicated login window · 专用登录窗口",
    )
    adapter.add_argument(
        "--cdp-port", type=int, help="Existing local debug browser · 已启动的本机调试浏览器"
    )
    for name in ("cookies", "download", "transcribe", "summarize"):
        ap.add_argument("--skip-" + name, action="store_true", help=argparse.SUPPRESS)
    return ap


def _resolve_source(a: argparse.Namespace, ap: argparse.ArgumentParser) -> None:
    """Classify the shorthand input without making requests or disclosing signed URLs."""
    a.livingroom_url = None
    value = a.source
    if not value:
        return
    if "://" in value:
        try:
            parts = urlsplit(value)
            if parts.scheme != "https":
                ap.error("Use HTTPS for remote media. 远程媒体请用 HTTPS。")
            if parts.hostname == "icourse.fudan.edu.cn" and parts.path.rstrip("/") == "/livingroom":
                a.livingroom_url = value
            else:
                a.url = value
        except ValueError:
            ap.error("Invalid media URL. 链接格式不正确。")
    elif Path(value).expanduser().is_dir():
        a.folder = Path(value)
    else:
        a.input = Path(value)


def parse_args(argv=None) -> argparse.Namespace:
    ap = parser()
    a = ap.parse_args(argv)
    sources = [
        a.source,
        a.demo,
        a.doctor,
        a.input,
        a.folder,
        a.url,
        a.resume,
        a.render,
        a.migrate,
        a.library,
        a.course_id,
    ]
    if sum(map(bool, sources)) != 1:
        ap.error("Choose one source. 请只选一个输入。第一次使用可运行 --demo --open。")
    _resolve_source(a, ap)
    if a.captions:
        if not (a.url or (a.input and a.input.suffix.lower() in MEDIA_EXTENSIONS)):
            ap.error(
                "--captions requires one media file or direct URL. 配套字幕只适用于单个音视频或直链。"
            )
        if a.force_from == "transcribe":
            ap.error("--captions skips speech recognition. 使用配套字幕时不能强制转写。")
    if bool(a.course_id) != bool(a.sub_id or a.all or a.list):
        ap.error("--course-id 需要且只能搭配 --sub-id、--all 或 --list 之一。")
    if a.limit is not None and (a.limit < 1 or not (a.all or a.folder)):
        ap.error("--limit 是批量模式专用的正整数。")
    if a.title and (
        a.folder or a.all or a.list or a.resume or a.render or a.demo or a.migrate or a.library
    ):
        ap.error("--title 仅用于单条原始输入。")
    if (a.resume or a.render or a.library) and a.output_dir:
        ap.error("--resume、--render 和 --library 直接处理指定目录，无需 --output-dir。")
    if a.output_language and (a.render or a.migrate or a.skip_summarize):
        ap.error("保留原笔记时不更改语言。请用 --resume DIR --mode MODE --output-language en 重新生成。")
    if a.resume and a.force_from == "download":
        ap.error("续跑模式不会下载，请使用原始输入命令。")
    if a.skip_summarize and a.force_from == "summary":
        ap.error("--skip-summarize 与 --force-from summary 冲突。")
    return a


def configured(a: argparse.Namespace) -> Config:
    # Demo and render must still work next to a broken config or an expired cloud key.
    cfg = Config() if (a.demo or a.render or a.library) and not a.config else load_config(a.config)
    model = a.model
    if model and Path(model).expanduser().is_dir():
        model = str(Path(model).expanduser().resolve())
    mode = a.mode or cfg["mode"]
    return cfg.override(
        mode=mode,
        output_dir=str(a.output_dir.expanduser().resolve()) if a.output_dir else None,
        whisper_device=a.device,
        whisper_model=model,
        whisper_compute_type=a.compute_type,
        whisper_batch_size=a.batch_size,
        whisper_language=a.language,
        output_language=a.output_language,
        whisper_hotwords=a.hotwords,
        word_timestamps=a.word_timestamps,
        summary_workers=a.workers,
        local_files_only=a.local_files_only,
        tenant_code=a.tenant_code,
        browser=a.browser,
        cdp_port=a.cdp_port,
        deepseek_summary_model=a.llm_model if mode == "ai" else None,
        local_model=a.llm_model if mode == "local" else None,
    )


def run(a: argparse.Namespace, cfg: Config) -> tuple[Path | None, int]:
    if a.doctor:
        return None, diagnose(cfg)
    if a.demo:
        return demo(cfg.output_dir, cfg["output_language"]), 0
    if a.library:
        return build_library(a.library, cfg["output_language"])
    if a.render:
        if not a.render.is_dir():
            raise DigestError("找不到笔记目录。")
        with job_lock(a.render):
            return render(a.render.resolve()), 0
    if a.migrate:
        return migrate_v1(a.migrate, cfg.output_dir), 0

    if a.skip_cookies or a.skip_download or a.skip_transcribe:
        log("[迁移] v2 不读取旧 Cookie。默认根据内容校验和复用进度，离线请用 --resume 目录。")
    if not (a.list or a.skip_summarize) and cfg["mode"] in ("ai", "local"):
        _ = cfg.endpoint, cfg.api_key
        if cfg["mode"] == "ai":
            log("[隐私] 云端 AI 将接收转写文本与分段笔记，可能产生费用。")
        else:
            log("[隐私] 仅连接配置的本机模型服务，请自行确认该服务的外发策略。")
    opts = Options(a.audio_format, a.keep_video, a.force_from or "", a.skip_summarize, a.title)
    runner = Runner(cfg, opts)
    if a.resume:
        return runner.resume(a.resume), 0
    if a.input or a.url:
        source = Source.local(a.input) if a.input else Source.direct(a.url)
        if a.captions:
            source = source.with_captions(a.captions)
        return runner.run(source, cfg.output_dir), 0
    if a.folder:
        folder = a.folder.expanduser().resolve()
        if not folder.is_dir():
            raise DigestError("输入目录不存在。")
        files = sorted(
            (
                p
                for p in folder.iterdir()
                if p.is_file()
                and not p.is_symlink()
                and p.suffix.lower() in MEDIA_EXTENSIONS | (SUBTITLES - {".json"})
            ),
            key=lambda p: p.name.casefold(),
        )
        jobs = [(Source.local(path), path.name) for path in files[: a.limit]]
        root = cfg.output_dir / f"{slug(folder.name)}-{fingerprint(str(folder))[:10]}"
        return run_batch(runner, root, jobs)

    if a.livingroom_url:
        ids = icourse_api.parse_livingroom_url(a.livingroom_url, cfg["tenant_code"])
        course, sub = ids["course_id"], ids["sub_id"]
        cfg = cfg.override(tenant_code=a.tenant_code or ids["tenant_code"])
    else:
        course, sub = icourse_api.identifier(a.course_id), a.sub_id
    tenant = icourse_api.identifier(cfg["tenant_code"])
    if sub:
        sub = icourse_api.identifier(sub)
    root = course_root(cfg, course)
    with ExitStack() as resources:

        @cache
        def browser():
            return resources.enter_context(icourse_api.connect(cfg))

        runner = Runner(cfg, opts, browser)
        if sub:
            return runner.run(Source.icourse(course, sub, tenant), root), 0
        items = browser().catalogue(course)
        playable = [row for row in items if row["status"] == "6"]
        log(f"[目录] 共 {len(items)} 节，{len(playable)} 节可回放。")
        if a.list:
            for row in items:
                status = "可回放" if row["status"] == "6" else "跳过"
                log(f"{row['sub_id']}\t{status}\t{row['title']}")
            return None, 0
        jobs = [
            (Source.icourse(course, row["sub_id"], tenant), row["title"]) for row in playable[: a.limit]
        ]
        return run_batch(runner, root, jobs)


def cli(argv=None) -> int:
    """International defaults for the v3 entry point. Explicit settings always win."""
    return main(argv, international=True)


def main(argv=None, *, international: bool = False) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    args = parse_args(argv)
    start = time.monotonic()
    try:
        cfg = configured(args)
        if international:
            cfg = cfg.override(
                output_language=None if cfg.was_set("output_language") else "en",
                whisper_language=None if cfg.was_set("whisper_language") else "auto",
            )
        path, failed = run(args, cfg)
        if path:
            if cfg["output_language"] == "en":
                label = "Partial failure" if failed else "Done"
                log(f"[{label}] {time.monotonic() - start:.1f}s → {path}")
            else:
                label = "部分任务失败" if failed else "完成"
                log(f"[{label}] {time.monotonic() - start:.1f} 秒 → {path}")
            if args.open:
                webbrowser.open(path.resolve().as_uri())
        return int(bool(failed))
    except KeyboardInterrupt:
        log("[中断] 进度已保留。重新运行同一命令可继续。")
        return 130
    except Exception as exc:
        print("[错误] " + public_error(exc), file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(cli() if __package__ == "pipeline_digest" else main())
