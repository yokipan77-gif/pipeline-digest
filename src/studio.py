"""Small native launcher. The desktop and CLI share argument validation and jobs."""

from __future__ import annotations

import queue
import sys
import threading
import webbrowser
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from . import __version__, pipeline
from . import studio_labels as labels
from .common import DigestError, public_error, reporter
from .config import Config, load_config
from .download import MEDIA_EXTENSIONS
from .transcript import SUBTITLES

# Retain the original Chinese arguments for scripts that use this helper directly.
SOURCES = {label: key for key, pair in labels.SOURCES.items() for label in pair}
SOURCES.update({"icourse 单节链接": "", "icourse 整门课 ID": "--course-id"})
MODES = {label: key for key, pair in labels.MODES.items() for label in pair}
DEFAULT = ("Default", "配置默认")
REPOSITORY = "https://github.com/yokipan77-gif/pipeline-digest"
COMMUNITY = REPOSITORY + "/discussions"
FEEDBACK = REPOSITORY + "/issues/new/choose"


def language_defaults(cfg: Config, language: str) -> Config:
    """English sessions detect speech automatically. Never replace configured choices."""
    if language != "en":
        return cfg
    return cfg.override(
        whisper_language=None if cfg.was_set("whisper_language") else "auto",
        output_language=None if cfg.was_set("output_language") else "en",
    )


@dataclass(frozen=True)
class Preferences:
    """Optional per-window choices. Never save credentials or write a config file."""

    language: str = ""
    output_language: str = ""
    words: str = ""
    precise: bool = False
    limit: int | None = None
    local_model: str = ""
    cloud_model: str = ""

    def apply(self, cfg: Config) -> Config:
        if self.limit is not None and self.limit < 1:
            raise DigestError("批量上限应为正整数。")
        return cfg.override(
            whisper_language=self.language or None,
            output_language=self.output_language or None,
            whisper_hotwords=self.words or None,
            word_timestamps=self.precise or None,
            local_model=self.local_model or None,
            deepseek_summary_model=self.cloud_model or None,
        )


def cloud_credentials(cfg: Config, prompt) -> Config | None:
    if cfg["mode"] != "ai":
        return cfg
    host = urlsplit(cfg.endpoint).hostname
    try:
        _ = cfg.api_key
        return cfg
    except DigestError:
        pass
    key = prompt(host)
    if not key or not key.strip():
        return None
    field = "deepseek_api_key" if host == "api.deepseek.com" else "api_key"
    return cfg.override(**{field: key.strip()})


def accepts_captions(kind: str, value: str) -> bool:
    value = value.strip().strip('"')
    return (kind == "--url" and value.lower().startswith("https://")) or (
        kind == "--input" and Path(value).suffix.lower() in MEDIA_EXTENSIONS
    )


def is_subtitle(kind: str, value: str) -> bool:
    return kind == "--input" and Path(value.strip().strip('"')).suffix.lower() in SUBTITLES


def arguments(
    source: str, value: str, mode: str, device: str, model: str, output: str, captions: str = ""
) -> list[str]:
    kind = SOURCES[source]
    value = value.strip().strip('"')
    if not value or value.startswith("-"):
        raise DigestError(
            "Choose a file or folder, or enter a link or course ID."
            if source == labels.SOURCES[kind][0]
            else "请先选择文件、目录或粘贴链接和课程 ID。"
        )
    args = [kind, value] if kind else [value]
    if kind == "--course-id":
        args.append("--all")
    paired = bool(captions and accepts_captions(kind, value))
    if paired:
        args.extend(["--captions", captions])
    if kind not in ("--render", "--migrate", "--library"):
        args.extend(["--mode", MODES[mode]])
        asr = not paired and not is_subtitle(kind, value)
        if asr and device not in DEFAULT:
            args.extend(["--device", device, "--compute-type", "auto"])
        if asr and model not in DEFAULT:
            args.extend(["--model", model])
    if output and kind not in ("--resume", "--render", "--library"):
        args.extend(["--output-dir", output])
    return args


class Studio:
    def __init__(self, root, *, language: str = "zh"):
        import tkinter as tk
        from tkinter import ttk

        self.root = root
        self.messages = queue.Queue()
        self.stop = threading.Event()
        self.busy = False
        self.result = None
        self.destination = ""
        self.preferences = Preferences()
        self.language = language
        self.state = "ready"
        self.static = {}
        self.captions = ""
        self.previous_kind = "--input"
        self.note_summary = self.speech_summary = ""
        self.path = tk.StringVar(root)
        height = min(730, max(620, self.root.winfo_screenheight() - 105))
        self.root.geometry(f"875x{height}")
        self.root.minsize(740, 620)
        self.root.configure(bg="#f7f9f6")
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.option_add("*Font", ("Microsoft YaHei UI", 10))
        frame = tk.Frame(root, bg="#f7f9f6", padx=28, pady=20)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(1, weight=1)
        frame.rowconfigure(10, weight=1)
        style = ttk.Style(root)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure(
            "TButton",
            padding=(12, 8),
            background="#eaf1ed",
            borderwidth=0,
            relief="flat",
            foreground="#1c3c35",
            font=("Microsoft YaHei UI", 10),
        )
        style.map("TButton", background=[("active", "#d9ebe3")])
        style.configure("TCombobox", padding=(7, 6), font=("Microsoft YaHei UI", 10))
        style.configure("TEntry", padding=(7, 7))
        style.configure("TProgressbar", thickness=4, background="#007764", troughcolor="#dde7df")

        style.configure("Link.TButton", foreground="#006b58", background="#f7f9f6", padding=(8, 5))

        def named(widget, en, zh):
            self.static[widget] = (en, zh)
            return widget

        def label(en, zh, row):
            item = named(tk.Label(frame, bg="#f7f9f6", fg="#344740", anchor="w"), en, zh)
            item.grid(row=row, column=0, padx=(0, 12), pady=6, sticky="w")
            return item

        def combo(parent, width, options=()):
            item = ttk.Combobox(parent, values=options, width=width, state="readonly")
            if options:
                item.current(0)
            return item

        def row(number, full=False):
            holder = tk.Frame(frame, bg="#f7f9f6")
            holder.grid(
                row=number, column=0 if full else 1, columnspan=2 if full else 1, sticky="ew", pady=5
            )
            return holder

        def button(parent, en, zh, command, **kw):
            return named(ttk.Button(parent, command=command, **kw), en, zh)

        def muted(parent, **kw):
            return tk.Label(parent, fg="#54685e", bg="#f7f9f6", anchor="w", **kw)

        header = row(0, True)
        title = tk.Label(
            header, text="Pipeline Digest", font=("Segoe UI", 20, "bold"), fg="#006b58", bg="#f7f9f6"
        )
        title.pack(side="left")
        named(muted(header, font=("Microsoft YaHei UI", 11)), "Studio", "录音笔记").pack(
            side="left", padx=12
        )
        self.locale = combo(header, 11, ["English", "简体中文"])
        self.locale.current(int(self.language == "zh"))
        self.locale.pack(side="right")
        self.locale.bind("<<ComboboxSelected>>", self.switch_language)
        self.demo = button(header, "Try demo", "体验示例", lambda: self.start("--demo"))
        self.demo.pack(side="right", padx=8)
        self.doctor = button(header, "Check setup", "检查环境", lambda: self.start("--doctor"))
        self.doctor.pack(side="right")
        label("Task", "输入类型", 1)
        top = row(1)
        self.source = combo(top, 26)
        self.source.pack(side="left")
        self.source.bind("<<ComboboxSelected>>", self.refresh)
        self.hint = muted(top, wraplength=345, justify="left")
        self.hint.pack(side="left", padx=10)
        label("Source", "来源", 2)
        entry = row(2)
        self.location = ttk.Entry(entry, textvariable=self.path)
        self.location.pack(side="left", fill="x", expand=True)
        self.choose = button(entry, "Browse…", "选择…", self.select)
        self.choose.pack(side="left", padx=(10, 0))
        self.caption_label = label("Captions", "配套字幕", 3)
        self.caption_row = row(3)
        self.caption_status = muted(self.caption_row, width=1)
        self.caption_status.pack(side="left", fill="x", expand=True)
        self.attach = ttk.Button(self.caption_row, command=self.select_captions)
        self.attach.pack(side="right")
        label("Notes", "处理方式", 4)
        settings = row(4)
        settings.columnconfigure(0, weight=1)
        self.mode = combo(settings, 16)
        self.mode.grid(row=0, column=0, sticky="ew")
        self.mode.bind("<<ComboboxSelected>>", self.refresh)
        named(muted(settings), "Device", "设备").grid(row=0, column=1, padx=(14, 5))
        self.device = combo(settings, 9)
        self.device.grid(row=0, column=2)
        named(muted(settings), "Whisper", "语音模型").grid(row=0, column=3, padx=(14, 5))
        self.model = combo(settings, 10)
        self.model.grid(row=0, column=4)
        self.privacy = muted(frame, justify="left", wraplength=565)
        self.privacy.grid(row=5, column=1, pady=(2, 6), sticky="ew")
        self.privacy.bind("<Configure>", lambda e: self.privacy.config(wraplength=max(260, e.width - 4)))
        label("Output", "输出位置", 6)
        out = row(6)
        self.dest = muted(out, width=1)
        self.dest.pack(side="left", fill="x", expand=True)
        self.change = button(out, "Change…", "更改…", self.select_output)
        self.change.pack(side="right")
        buttons = row(7, True)
        self.go = tk.Button(
            buttons,
            command=self.start,
            padx=23,
            pady=8,
            relief="flat",
            fg="white",
            bg="#006b58",
            activebackground="#095549",
            activeforeground="white",
        )
        self.go.pack(side="left")
        self.cancel = button(buttons, "Stop", "停止", self.request_stop, state="disabled")
        self.cancel.pack(side="left", padx=8)
        self.options = button(buttons, "Options…", "处理选项…", self.configure)
        self.options.pack(side="left")
        self.view = button(buttons, "Open result", "打开结果", self.open_result, state="disabled")
        self.view.pack(side="right")
        self.bar = ttk.Progressbar(frame, mode="indeterminate")
        self.bar.grid(row=8, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        status = row(9, True)
        self.status = muted(status)
        self.status.pack(side="left")
        self.summary = muted(status)
        self.summary.pack(side="right")
        self.log = tk.Text(
            frame,
            bg="#172c27",
            fg="#dfefe7",
            font=("Microsoft YaHei UI", 10),
            relief="flat",
            state="disabled",
            height=6,
            width=1,
            padx=14,
            pady=12,
            wrap="word",
        )
        self.log.grid(row=10, column=0, columnspan=2, sticky="nsew")
        links = row(11, True)
        named(
            muted(links),
            "GitHub posts are public. Keep course files private.",
            "GitHub 讨论与反馈均公开，请勿上传私人资料。",
        ).pack(side="left")
        self.feedback = button(
            links, "Feedback ↗", "反馈 ↗", lambda: self.open_link(FEEDBACK), style="Link.TButton"
        )
        self.feedback.pack(side="right")
        self.community = button(
            links, "Community ↗", "社区 ↗", lambda: self.open_link(COMMUNITY), style="Link.TButton"
        )
        self.community.pack(side="right")
        self.path.trace_add("write", self.path_changed)
        self.started = False
        self.switch_language()
        self.root.after(100, self.drain)

    def t(self, en, zh):
        return zh if self.language == "zh" else en

    def switch_language(self, event=None):
        self.language = "zh" if self.locale.current() == 1 else "en"
        self.root.title(f"Pipeline Digest · {self.t('Studio', '录音笔记')}   {__version__}")
        for widget, pair in self.static.items():
            widget.config(text=self.t(*pair))
        for box, choices in (
            (self.source, [self.t(*pair) for pair in labels.SOURCES.values()]),
            (self.mode, [self.t(*pair) for pair in labels.MODES.values()]),
            (self.device, [self.t(*DEFAULT), "auto", "cuda", "cpu"]),
            (self.model, [self.t(*DEFAULT), "tiny", "base", "small", "medium", "turbo", "large-v3"]),
        ):
            index = max(0, box.current())
            box.config(values=choices)
            box.current(index)
        if not self.started:
            self.log.config(state="normal")
            self.log.delete("1.0", "end")
            self.append(
                self.t(
                    "Choose Try demo for an offline sample. No account, model or API key is needed.",
                    "点击「体验示例」，搜索“权重”，试着从时间戳找到原句。",
                )
            )
            self.append(
                self.t(
                    "Use only material you have permission to process. Some log entries are in Chinese.",
                    "示例无需账号或模型。请只处理已获授权的内容，详见 docs/USAGE.md。",
                )
            )
        self.set_status(self.state)
        self.refresh()

    def set_status(self, state):
        self.state = state
        self.status.config(text=self.t(*labels.STATUS[state]))

    def open_link(self, url):
        try:
            if webbrowser.open(url):
                return
        except (OSError, webbrowser.Error):
            pass
        self.append(self.t("Open this link in a browser. ", "请在浏览器中打开此地址。") + url)

    def path_changed(self, *_):
        self.captions = ""
        self.refresh_captions()

    def refresh_captions(self):
        kind = SOURCES[self.source.get()]
        value = self.path.get()
        subtitle = is_subtitle(kind, value)
        if kind in ("--input", "--url") and not subtitle:
            self.caption_label.grid()
            self.caption_row.grid()
            self.caption_status.config(
                text=self.captions[-60:]
                or self.t(
                    "Optional · use local SRT, VTT or JSON instead of speech recognition.",
                    "可选 · 使用本地 SRT、VTT 或转写 JSON，跳过语音识别。",
                )
            )
            self.attach.config(
                state="disabled" if self.busy or not accepts_captions(kind, value) else "normal",
                text=self.t("Remove", "移除") if self.captions else self.t("Attach…", "选择…"),
            )
        else:
            self.caption_label.grid_remove()
            self.caption_row.grid_remove()
        recognize = (
            kind not in ("--render", "--library", "--migrate") and not self.captions and not subtitle
        )
        for box in (self.model, self.device):
            box.config(state="readonly" if recognize and not self.busy else "disabled")
        prefix = (
            self.speech_summary
            if recognize
            else (self.t("Captions", "字幕") + "  ·  " if self.captions or subtitle else "")
        )
        self.summary.config(text=prefix + self.note_summary)

    def refresh(self, event=None):
        kind = SOURCES[self.source.get()]
        if kind != self.previous_kind:
            self.previous_kind = kind
            self.captions = ""
        same = kind in ("--resume", "--render", "--library")
        processing = kind not in ("--migrate", "--render", "--library")
        self.location.config(state="disabled" if self.busy else "normal")
        self.choose.config(
            state="disabled" if self.busy or kind in ("", "--url", "--course-id") else "normal"
        )
        hint = self.t(*labels.HINTS.get(kind, ("Select the lesson folder.", "请选择笔记目录")))
        if kind in ("--folder", "--course-id") and self.preferences.limit:
            hint = self.t("First {} items", "只处理前 {} 项").format(self.preferences.limit)
        self.hint.config(text=hint)
        for box in (self.source, self.locale):
            box.config(state="disabled" if self.busy else "readonly")
        self.mode.config(state="readonly" if processing and not self.busy else "disabled")
        self.options.config(
            state="normal" if (processing or kind == "--library") and not self.busy else "disabled"
        )
        self.change.config(state="disabled" if same or self.busy else "normal")
        self.dest.config(
            text=self.t("Update in place", "在原笔记目录内更新")
            if same
            else self.destination[-56:]
            or self.t("Configured folder (default ./output)", "使用配置目录，默认 ./output")
        )
        mode = MODES[self.mode.get()]
        notice = self.t(
            *labels.NOTICES[mode if processing else "--library" if kind == "--library" else "--render"]
        )
        self.note_summary = self.speech_summary = ""
        if processing or kind == "--library":
            try:
                cfg = self.settings(
                    Config() if kind == "--library" else load_config().override(mode=mode)
                )
                if processing and mode in ("ai", "local"):
                    notice = f"{urlsplit(cfg.endpoint).netloc} · {cfg.model}   {notice}"
                self.note_summary = self.t("Notes", "笔记") + " " + cfg["output_language"]
                if processing:
                    self.speech_summary = (
                        self.t("Speech", "语音") + " " + cfg["whisper_language"] + "  ·  "
                    )
            except DigestError as exc:
                notice = str(exc)
        self.refresh_captions()
        self.go.config(
            text=self.t("Send to cloud AI", "开始云端总结")
            if processing and mode == "ai"
            else self.t("Start", "开始处理")
        )
        self.privacy.config(text=notice, fg="#94452a" if processing and mode == "ai" else "#54685e")

    def settings(self, cfg):
        return self.preferences.apply(language_defaults(cfg, self.language))

    def configure(self):
        import tkinter as tk
        from tkinter import messagebox, ttk

        win = tk.Toplevel(self.root)
        win.title(self.t("Options", "处理选项"))
        win.transient(self.root)
        win.resizable(False, False)
        form = ttk.Frame(win, padding=22)
        form.pack()
        current = self.preferences
        fields = {}
        for i, (name, pair) in enumerate(labels.OPTIONS.items()):
            ttk.Label(form, text=self.t(*pair)).grid(row=i, column=0, sticky="w", padx=(0, 14), pady=5)
            field = ttk.Entry(form, width=32)
            field.insert(0, getattr(current, name) or "")
            field.grid(row=i, column=1, sticky="ew", pady=5)
            fields[name] = field
        precise = tk.BooleanVar(win, current.precise)
        ttk.Checkbutton(
            form,
            text=self.t("Align word timestamps (slower)", "启用词级对齐，细化字幕时间（更慢）"),
            variable=precise,
        ).grid(row=6, column=0, columnspan=2, sticky="w", pady=10)
        ttk.Label(
            form,
            text=self.t(
                "Leave blank to use defaults. Options apply to this window only.",
                "留空沿用配置。批量上限留空将处理全部。仅在本窗口有效。",
            ),
        ).grid(row=7, column=0, columnspan=2, sticky="w", pady=(0, 16))

        def apply():
            values = {name: entry.get().strip() for name, entry in fields.items()}
            try:
                values["limit"] = int(values["limit"]) if values["limit"] else None
                if values["limit"] is not None and values["limit"] < 1:
                    raise ValueError
                if values["output_language"] not in ("", "zh", "en"):
                    raise DigestError(self.t("Choose en or zh for notes.", "笔记语言请选择 en 或 zh。"))
                chosen = Preferences(**values, precise=precise.get())
                chosen.apply(Config())
            except (ValueError, DigestError) as exc:
                messagebox.showerror(
                    self.t("Check options", "选项有误"),
                    str(exc)
                    if isinstance(exc, DigestError)
                    else self.t("The batch limit must be a positive integer.", "批量上限应为正整数。"),
                    parent=win,
                )
                return
            self.preferences = chosen
            self.refresh()
            win.destroy()

        ttk.Button(form, text=self.t("Apply", "应用"), command=apply).grid(row=8, column=1, sticky="e")
        win.bind("<Escape>", lambda e: win.destroy())
        win.bind("<Return>", lambda e: apply())
        win.grab_set()
        fields["language"].focus_set()

    def select_captions(self):
        from tkinter import filedialog

        self.captions = (
            ""
            if self.captions
            else filedialog.askopenfilename(
                parent=self.root,
                filetypes=[(self.t("Timed captions", "配套字幕"), "*.srt *.vtt *.json")],
            )
        )
        self.refresh_captions()

    def select(self):
        from tkinter import filedialog

        path = (
            filedialog.askopenfilename()
            if SOURCES[self.source.get()] == "--input"
            else filedialog.askdirectory()
        )
        if path:
            self.path.set(path)

    def select_output(self):
        from tkinter import filedialog

        self.destination = filedialog.askdirectory() or self.destination
        self.refresh()

    def append(self, message):
        self.log.config(state="normal")
        self.log.insert("end", message + "\n")
        self.log.see("end")
        self.log.config(state="disabled")

    def start(self, special=None):
        if self.busy:
            return
        try:
            if special:
                argv = [special]
                if special == "--demo" and self.destination:
                    argv.extend(["--output-dir", self.destination])
                if special == "--doctor":
                    argv.extend(["--mode", MODES[self.mode.get()]])
                    if self.device.current() > 0:
                        argv.extend(["--device", self.device.get(), "--compute-type", "auto"])
                    if self.model.current() > 0:
                        argv.extend(["--model", self.model.get()])
            else:
                argv = arguments(
                    self.source.get(),
                    self.location.get(),
                    self.mode.get(),
                    self.device.get(),
                    self.model.get(),
                    self.destination,
                    self.captions,
                )
                if self.preferences.limit and ("--all" in argv or "--folder" in argv):
                    argv.extend(["--limit", str(self.preferences.limit)])
            args = pipeline.parse_args(argv)
            cfg = pipeline.configured(args)
            if not (args.migrate or args.render):
                cfg = self.settings(cfg)
                if not args.doctor and cfg["mode"] == "ai":
                    from tkinter.simpledialog import askstring

                    cfg = cloud_credentials(
                        cfg,
                        lambda host: askstring(
                            self.t("Cloud summary", "本次云端总结"),
                            self.t(
                                f"{host} will receive the transcript and notes. Charges may apply.\n"
                                "Enter a key for this task only. It will not be saved.",
                                f"接收方为 {host}，将发送转写和笔记，可能产生费用。\n"
                                "请输入该服务的 API Key，仅用于本次任务，不写入磁盘。",
                            ),
                            show="*",
                            parent=self.root,
                        ),
                    )
                    if cfg is None:
                        self.append(self.t("Cloud processing cancelled.", "已取消本次云端任务。"))
                        return
        except DigestError as exc:
            self.append(str(exc))
            return
        except SystemExit:
            self.append(self.t("Check the input and options.", "请检查输入和选项。"))
            return
        self.busy = True
        self.stop.clear()
        self.set_status("running")
        self.started = True
        self.refresh()
        self.bar.start(14)
        for button in (self.go, self.demo, self.doctor, self.view, self.options):
            button.config(state="disabled")
        self.cancel.config(state="normal")
        self.append("—" * 24)
        threading.Thread(target=self.work, args=(args, cfg), daemon=False).start()

    def work(self, args, cfg):
        def report(message):
            self.messages.put(("log", message))
            if self.stop.is_set():
                raise KeyboardInterrupt

        token = reporter.set(report)
        try:
            path, failures = pipeline.run(args, cfg)
            self.messages.put(("done", (path, "warning" if failures else "done")))
        except KeyboardInterrupt:
            self.messages.put(("done", (None, "stopped")))
        except Exception as exc:
            self.messages.put(("log", public_error(exc)))
            self.messages.put(("done", (None, "error")))
        finally:
            reporter.reset(token)

    def drain(self):
        while not self.messages.empty():
            event, value = self.messages.get()
            if event == "log":
                self.append(value)
                continue
            self.result, message = value
            self.busy = False
            self.set_status(message)
            self.bar.stop()
            self.cancel.config(state="disabled")
            for button in (self.go, self.demo, self.doctor):
                button.config(state="normal")
            self.refresh()
            if self.result:
                self.append(str(self.result))
                self.view.config(state="normal")
        self.root.after(100, self.drain)

    def open_result(self):
        if self.result:
            webbrowser.open(self.result.resolve().as_uri())

    def request_stop(self):
        self.stop.set()
        self.set_status("stopping")
        self.cancel.config(state="disabled")

    def close(self):
        if self.busy:
            self.request_stop()
        else:
            self.root.destroy()


def main() -> int:
    try:
        import tkinter as tk
    except ImportError:
        print("请安装 Tk，或运行 pipeline-digest --help 查看命令行用法。", file=sys.stderr)
        return 1
    try:
        root = tk.Tk()
    except tk.TclError:
        print(
            "当前没有可用的桌面。请运行 pipeline-digest --help 查看命令行用法。",
            file=sys.stderr,
        )
        return 1
    Studio(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
