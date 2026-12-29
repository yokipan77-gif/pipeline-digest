import time

import pytest

from src import pipeline, studio
from src.common import DigestError
from src.config import Config
from src.studio import Preferences, cloud_credentials


def test_only_ask_cloud_when_needed(monkeypatch):
    def unexpected(host):
        pytest.fail(f"unexpected prompt for {host}")

    for mode in ("local", "extractive", "transcript"):
        cfg = Config({"mode": mode})
        assert cloud_credentials(cfg, unexpected) is cfg
    cloud = Config({"mode": "ai"})
    assert cloud_credentials(cloud, lambda _: None) is None
    hosts = []

    def prompt(host):
        hosts.append(host)
        return " temporary "

    session = cloud_credentials(cloud, prompt)
    assert session.api_key == "temporary"
    assert cloud_credentials(session, unexpected) is session
    with pytest.raises(DigestError):
        _ = cloud.api_key
    monkeypatch.setenv("DEEPSEEK_API_KEY", "from-env")
    assert cloud_credentials(cloud, unexpected).api_key == "from-env"
    custom = cloud.override(deepseek_base_url="https://provider.example.test/v1")
    assert cloud_credentials(custom, prompt).api_key == "temporary"
    assert hosts == ["api.deepseek.com", "provider.example.test"]
    with pytest.raises(DigestError):
        cloud_credentials(cloud.override(deepseek_base_url="http://bad.test"), unexpected)


def test_studio_preferences_do_not_replace_unselected_options():
    cfg = Config({"mode": "local", "whisper_language": "en", "word_timestamps": True})
    updated = Preferences(local_model="test", words="辛普森悖论").apply(cfg)
    assert updated.model == "test" and updated["whisper_hotwords"] == "辛普森悖论"
    assert updated["whisper_language"] == "en" and updated["word_timestamps"]
    assert cfg.model != "test" and cfg["whisper_hotwords"] == ""
    with pytest.raises(DigestError):
        Preferences(limit=-1).apply(cfg)
    with pytest.raises(DigestError):
        Preferences(words="a" * 401).apply(cfg)


def test_doctor_without_asr_fails_for_explicit_cuda(monkeypatch, tmp_path):
    from src import doctor

    monkeypatch.setattr(doctor.importlib.util, "find_spec", lambda target: None)
    monkeypatch.setattr(doctor, "ffmpeg", lambda cfg: "no-such-program")
    assert doctor.diagnose(Config()) == 0
    assert doctor.diagnose(Config({"whisper_device": "cuda"})) == 1


@pytest.mark.parametrize(
    ("locale", "configured", "expected"),
    [
        ("zh", {}, "zh"),
        ("en", {}, "en"),
        ("zh", {"output_language": "en"}, "en"),
        ("en", {"output_language": "zh"}, "zh"),
    ],
)
def test_desktop_note_language(locale, configured, expected):
    assert studio.language_defaults(Config(configured), locale)["output_language"] == expected


def test_english_desktop_defaults_preserve_file_and_session_choices():
    cfg = Config()
    auto = studio.language_defaults(cfg, "en")
    assert (auto["whisper_language"], auto["output_language"]) == ("auto", "en")
    assert studio.language_defaults(cfg, "zh") is cfg
    explicit = Config({"whisper_language": "zh", "output_language": "zh"}).override(mode="local")
    configured = studio.language_defaults(explicit, "en")
    assert (configured["whisper_language"], configured["output_language"]) == ("zh", "zh")
    custom = Preferences(language="fr", output_language="en").apply(configured)
    assert (custom["whisper_language"], custom["output_language"]) == ("fr", "en")


def test_desktop_pairs_only_supported_inputs_with_local_captions():
    for source, value, is_media in (
        ("Recording or captions", "talk.mp4", True),
        ("HTTPS 媒体直链", "https://example.test/video.mp4", True),
        ("Recording or captions", "transcript.SRT", False),
        ("Folder of files", "videos", False),
        ("Search across lessons", "notes", False),
        ("icourse 整门课 ID", "123", False),
    ):
        args = studio.arguments(source, value, "Local excerpts", "cuda", "small", "out", "lecture 1.vtt")
        parsed = pipeline.parse_args(args)
        if is_media:
            assert str(parsed.captions) == "lecture 1.vtt"
            assert not parsed.device and not parsed.model
        else:
            assert not parsed.captions


def test_native_desktop_language_links_and_offline_demo(monkeypatch, tmp_path):
    tk = pytest.importorskip("tkinter")
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("Tk needs a display")
    root.withdraw()
    links = []
    monkeypatch.setattr(studio.webbrowser, "open", lambda url: links.append(url) or True)
    try:
        app = studio.Studio(root)
        root.update_idletasks()
        assert app.language == "zh" and app.demo["text"] == "体验示例"
        assert "录音笔记" in root.title()
        app.locale.current(0)
        app.switch_language()
        assert app.source.current() == 0 and app.demo["text"] == "Try demo"
        assert app.source["values"][-2].startswith("Fudan icourse")
        assert app.attach.instate(("disabled",))
        app.path.set("private recording.mp4")
        assert app.attach.instate(("!disabled",))
        app.mode.current(3)
        app.refresh()
        assert "cloud provider" in app.privacy["text"]
        assert "api.deepseek.com" in app.privacy["text"]
        monkeypatch.setattr("tkinter.filedialog.askopenfilename", lambda **kw: "private captions.vtt")
        app.attach.invoke()
        assert app.model.instate(("disabled",))
        assert "Captions" in app.summary["text"]
        app.locale.current(1)
        app.switch_language()
        assert app.source.get() == "本地文件 / 字幕" and app.mode.get() == "云端 AI"
        assert app.path.get() == "private recording.mp4" and app.captions == "private captions.vtt"
        assert not links
        app.community.invoke()
        app.feedback.invoke()
        assert links == [
            "https://github.com/yokipan77-gif/pipeline-digest/discussions",
            "https://github.com/yokipan77-gif/pipeline-digest/issues/new/choose",
        ]
        app.path.set("different.mp4")
        assert app.captions == "" and app.model.instate(("readonly",))
        app.attach.invoke()
        app.source.current(2)
        app.refresh()
        assert not app.captions and not app.caption_row.grid_info()
        app.destination = str(tmp_path / "reports")
        for index, folder, state in ((1, "demo", "已完成"), (0, "demo-en", "Done")):
            app.locale.current(index)
            app.switch_language()
            app.demo.invoke()
            deadline = time.monotonic() + 5
            while app.busy and time.monotonic() < deadline:
                root.update()
                time.sleep(0.01)
            assert not app.busy and app.status["text"] == state
            assert app.result == tmp_path / "reports" / folder / "summary.html"
        assert len(links) == 2
    finally:
        root.destroy()
