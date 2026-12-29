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
        add_help=False,
        usage=argparse.SUPPRESS,
        description="""Pipeline Digest · 录音笔记
将音视频或字幕整理成可搜索、可回听的离线笔记。

  pipeline-digest --demo --open
  pipeline-digest lesson.srt --open
  pipeline-digest talk.mp4 --captions talk.vtt --open
  pipeline-digest --library output --open""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""默认在本机摘录原句，生成中文笔记。英文笔记请加 --output-language en。
--mode ai 会把转写和笔记发给配置的云端服务。
使用指南  https://github.com/yokipan77-gif/pipeline-digest/blob/main/docs/USAGE.md""",
    )
    general = ap.add_argument_group("常用选项")
    general.add_argument("-h", "--help", action="help", help="显示使用说明")
    general.add_argument(
        "--version", action="version", help="显示版本号", version=f"%(prog)s {__version__}"
    )
    general.add_argument(
        "source", nargs="?", metavar="输入", help="本地音视频、字幕、文件夹或 HTTPS 媒体直链"
    )
    entry = general.add_mutually_exclusive_group()
    entry.add_argument("--demo", action="store_true", help="离线示例")
    entry.add_argument("--doctor", action="store_true", help="环境检查")
    entry.add_argument(
        "--input", type=Path, metavar="FILE", help="音视频、SRT、WebVTT 或带时间的 JSON 文件"
    )
    entry.add_argument("--folder", type=Path, help="批处理本层文件")
    entry.add_argument("--url", metavar="HTTPS", help="音视频直链")
    entry.add_argument("--resume", type=Path, metavar="DIR", help="从已有音轨或转写继续处理")
    entry.add_argument("--render", type=Path, metavar="DIR", help="重新排版")
    entry.add_argument("--migrate", type=Path, metavar="V1_DIR", help="升级旧笔记")
    entry.add_argument("--library", type=Path, metavar="DIR", help="跨课检索")
    entry.add_argument("--course-id", help="复旦课程 ID")
    general.add_argument(
        "--captions",
        type=Path,
        metavar="FILE",
        help="载入同步的 SRT、VTT 或转写 JSON，跳过语音识别",
    )
    general.add_argument("--limit", type=int, help="批量上限")
    general.add_argument("--config", type=Path, help="配置文件")
    general.add_argument("--output-dir", type=Path, help="输出目录")
    general.add_argument("--title", help="标题")
    general.add_argument(
        "--output-language", choices=("zh", "en"), help="笔记语言，默认 zh（中文），英文用 en"
    )
    general.add_argument(
        "--mode",
        choices=["extractive", "transcript", "local", "ai"],
        help="摘录、转写、本机或云端模型",
    )
    general.add_argument("--llm-model", help="聊天模型名称")
    general.add_argument("--workers", type=int, help="并行总结数，范围 1 至 8")
    general.add_argument("--audio-format", choices=["opus", "wav"], default="opus", help="音轨格式")
    general.add_argument("--keep-video", action="store_true", help="保留下载原件")
    general.add_argument(
        "--force-from",
        choices=["download", "transcribe", "summary"],
        help="从下载、转写或摘要阶段重新开始",
    )
    general.add_argument("--open", action="store_true", help="完成后在浏览器中打开笔记")
    speech = ap.add_argument_group("本机语音识别")
    speech.add_argument("--language", help="录音语种，如 auto、zh 或 en")
    speech.add_argument("--device", choices=["auto", "cuda", "cpu"], help="推理设备")
    speech.add_argument("--model", help="型号或模型目录")
    speech.add_argument("--compute-type", help="计算精度，如 float16 或 int8")
    speech.add_argument("--batch-size", type=int, help="转写批次大小")
    speech.add_argument("--hotwords", help="提供专有名词以辅助识别")
    speech.add_argument(
        "--word-timestamps",
        action="store_true",
        default=None,
        help="词级对齐",
    )
    speech.add_argument(
        "--local-files-only",
        action="store_true",
        default=None,
        help="仅用已有模型",
    )
    adapter = ap.add_argument_group(
        "复旦 icourse（可选）",
        "输入已授权的课程回放链接，或将 --course-id 与下列一项搭配使用。",
    )
    course = adapter.add_mutually_exclusive_group()
    course.add_argument("--sub-id", help="单节 ID")
    course.add_argument("--all", action="store_true", help="整门课录像")
    course.add_argument("--list", action="store_true", help="查看目录")
    adapter.add_argument("--tenant-code", help="租户，默认 222")
    adapter.add_argument(
        "--browser",
        choices=["chrome", "msedge", "chromium"],
        help="专用登录窗口",
    )
    adapter.add_argument("--cdp-port", type=int, help="已启动的本机调试浏览器")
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
                ap.error("远程媒体请用 HTTPS。")
            if parts.hostname == "icourse.fudan.edu.cn" and parts.path.rstrip("/") == "/livingroom":
                a.livingroom_url = value
            else:
                a.url = value
        except ValueError:
            ap.error("链接格式不正确。")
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
        ap.error("请只选一个输入。第一次使用可运行 --demo --open。")
    _resolve_source(a, ap)
    if a.captions:
        if not (a.url or (a.input and a.input.suffix.lower() in MEDIA_EXTENSIONS)):
            ap.error("--captions 只适用于单个音视频或直链。")
        if a.force_from == "transcribe":
            ap.error("使用 --captions 配套字幕时不能强制转写。")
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
    """Detect speech automatically unless configured. Notes default to Chinese."""
    return main(argv, international=True)


def main(argv=None, *, international: bool = False) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    args = parse_args(argv)
    start = time.monotonic()
    try:
        cfg = configured(args)
        if international and not cfg.was_set("whisper_language"):
            cfg = cfg.override(whisper_language="auto")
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
