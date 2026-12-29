"""The common entry points work without a campus account or ASR dependencies."""

from pathlib import Path

import pytest

from src import download, icourse_api, pipeline, transcribe
from src.common import DigestError, read_json, write_json
from src.config import Config
from src.jobs import Options, Runner, Source


def test_v3_defaults_respect_explicit_choices(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    actual = []

    def capture(args, cfg):
        actual.append((cfg["output_language"], cfg["whisper_language"]))
        return None, 0

    monkeypatch.setattr(pipeline, "run", capture)
    assert pipeline.cli(["talk.mp4"]) == 0
    assert pipeline.main(["talk.mp4"]) == 0
    write_json(Path("config.json"), {"whisper_language": "zh", "output_language": "zh"})
    assert pipeline.cli(["talk.mp4"]) == 0
    assert pipeline.cli(["talk.mp4", "--output-language", "en", "--language", "fr"]) == 0
    write_json(Path("config.json"), {"whisper_language": "ja", "output_language": "en"})
    assert pipeline.cli(["talk.mp4"]) == 0
    assert actual == [("zh", "auto"), ("zh", "zh"), ("zh", "zh"), ("en", "fr"), ("en", "ja")]
    cfg = Config({"mode": "local"}).override(output_language=None).override(whisper_language="en")
    assert cfg.was_set("mode") and cfg.was_set("whisper_language")
    assert not cfg.was_set("output_language")


def test_file_folder_media_and_optional_adapter(tmp_path):
    parse = pipeline.parse_args
    assert parse(["talk.mp4"]).input == Path("talk.mp4")
    assert parse([str(tmp_path)]).folder == tmp_path
    url = "https://media.example.org/talk.mp4?token=PRIVATE"
    assert parse([url]).url == url
    room = icourse_api.livingroom_url("abc", "def", "222")
    assert parse([room]).livingroom_url == room
    assert parse([room]).url is None
    assert parse(["--url", url]).url == url


@pytest.mark.parametrize(
    "args",
    [
        ["http://example.org/x.mp4?token=PRIVATE"],
        ["talk.mp4", "--demo"],
        ["talk.vtt", "--captions", "x.srt"],
        ["--folder", ".", "--captions", "x.srt"],
        ["--demo", "--captions", "x.srt"],
        ["video.mp4", "--captions", "x.srt", "--force-from", "transcribe"],
    ],
)
def test_bad_sources_do_not_leak_links(args, capsys):
    with pytest.raises(SystemExit):
        pipeline.parse_args(args)
    assert "PRIVATE" not in capsys.readouterr().err


def _unexpected(*args, **kwargs):
    pytest.fail("Unexpected network, browser, media or ASR call")


def test_reject_bad_captions_before_download(tmp_path, monkeypatch):
    monkeypatch.setattr(download, "download_https", _unexpected)
    monkeypatch.setattr(download, "ffmpeg", _unexpected)
    source = Source.direct("https://example.org/file.mp4")
    with pytest.raises(DigestError):
        source.with_captions(tmp_path / "missing.srt")
    invalid = tmp_path / "bad.vtt"
    invalid.write_text("bad", encoding="utf-8")
    with pytest.raises(DigestError):
        Runner(Config(), Options()).run(source.with_captions(invalid), tmp_path)


@pytest.mark.parametrize("direct", [False, True])
def test_synced_captions_skip_asr_keep_media_and_reuse_audio(tmp_path, monkeypatch, direct):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(icourse_api, "connect", _unexpected)
    monkeypatch.setattr(transcribe, "Engine", _unexpected)
    monkeypatch.setattr(download, "ffmpeg", lambda cfg: "unused")
    recordings = []

    def fetch(url, target):
        assert direct
        target.write_bytes(b"input")

    def extract(media, target, cfg):
        assert media.read_bytes() == b"input"
        recordings.append(target)
        target.write_bytes(b"track")

    monkeypatch.setattr(download, "download_https", fetch)
    monkeypatch.setattr(download, "extract_audio", extract)
    Path("talk.mp4").write_bytes(b"input")
    path = "https://example.org/f.mp4?token=PRIVATE" if direct else "talk.mp4"
    src = Source.direct(path) if direct else Source.local(Path(path))
    captions = Path("timing.json")

    def write(text):
        write_json(
            captions,
            {
                "audio_path": "PRIVATE",
                "user": "PRIVATE",
                "segments": [{"start": 1, "end": 4, "text": text, "path": "PRIVATE"}],
            },
        )

    write("We have 18 examples.")
    args = [path, "--captions", str(captions), "--title", "Workshop"]
    assert pipeline.cli(args) == 0
    root = src.with_captions(captions).directory(Path("output"))
    assert root != src.directory(Path("output"))
    report = root / "summary.html"
    assert 'src="audio.opus"' in report.read_text(encoding="utf-8")
    assert "18 examples" in report.read_text(encoding="utf-8")
    assert all(b"PRIVATE" not in f.read_bytes() for f in root.iterdir() if f.is_file())
    assert read_json(root / "transcript.json")["device"] == "import"
    write("We have 19 examples.")
    assert pipeline.cli(args) == 0
    assert len(recordings) == 1 and "19 examples" in report.read_text(encoding="utf-8")
    captions.unlink()
    assert pipeline.cli(["--resume", str(root)]) == 0
    assert "19 examples" in report.read_text(encoding="utf-8")
    (root / "transcript.json").unlink()
    assert pipeline.cli(["--resume", str(root)]) == 1
