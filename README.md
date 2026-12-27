# Pipeline Digest

[![Tests](https://github.com/yokipan77-gif/pipeline-digest/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/yokipan77-gif/pipeline-digest/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/yokipan77-gif/pipeline-digest?color=006b54)](https://github.com/yokipan77-gif/pipeline-digest/releases/latest)
[![Python](https://img.shields.io/badge/python-3.10%2B-28547a)](pyproject.toml)
[![License](https://img.shields.io/badge/license-MIT-53685f)](LICENSE)

**Turn recordings into searchable offline notes.** Find a phrase in a lecture, tutorial or interview, replay the exact passage and save the parts worth revisiting. Speech recognition runs on your GPU or CPU. AI summaries are optional.

[**Try the live demo**](https://yokipan77-gif.github.io/pipeline-digest/) · [Download v3.0.0](https://github.com/yokipan77-gif/pipeline-digest/releases/tag/v3.0.0) · [English guide](docs/README.en.md) · [简体中文](README.zh-CN.md) · [Community](https://github.com/yokipan77-gif/pipeline-digest/discussions) · [Feedback](https://github.com/yokipan77-gif/pipeline-digest/issues/new?template=trial.yml)

## Try a real study task

In this fictional statistics lesson, method A wins on both tests, yet B wins overall. What happens when both tests carry equal weight?

[![Search for weights, select 08:32 and return to the same five results.](docs/assets/find-a-passage.gif)](https://yokipan77-gif.github.io/pipeline-digest/)

1. [Open the notebook](https://yokipan77-gif.github.io/pipeline-digest/showcase/simpsons-paradox.en.html) or [download one HTML file](https://github.com/yokipan77-gif/pipeline-digest/releases/download/v3.0.0/simpsons-paradox.en.html). No installation, account or API key required.
2. Press `/` and search for `weights`. Select **08:32** to read the surrounding explanation.
3. Bookmark the passage. Under **Saved**, export your review sheet. Then try the second question under **Quiz**.

The demo uses [17 fictional passages](docs/showcase/simpsons-paradox.en.json). Reports made from recordings also have audio playback. [See the search in 17 seconds](https://github.com/yokipan77-gif/pipeline-digest/releases/download/v3.0.0/quickstart.mp4), [watch the 54-second tour](docs/DEMOS.md) or [inspect a local Qwen3 4B result](https://yokipan77-gif.github.io/pipeline-digest/showcase/qwen3-4b.en.html).

## Start with what you have

| Input | What you need | Example |
| --- | --- | --- |
| SRT, WebVTT or timed transcript JSON | Python 3.10+ | `pipeline-digest lesson.vtt` |
| Recording and synchronized captions | FFmpeg or `.[media]` | `pipeline-digest talk.mp4 --captions talk.srt` |
| Recording without captions | `.[asr]` and a Whisper model | `pipeline-digest workshop.mp3 --model small` |
| Authorized direct HTTPS media link | Same as the corresponding recording | `pipeline-digest --url "https://example.org/lecture.mp4"` |
| Folder of recordings or captions | Dependencies for those files | `pipeline-digest --folder lessons --limit 2` |

The website example is a placeholder. Use a link that returns the actual media file. Streaming playlists, protected streams and arbitrary video webpages are unsupported. [Fudan icourse](docs/integrations/fudan-icourse.md) is an optional integration for authorized users. Other inputs require no university login or browser automation.

## Install

Run these commands in an activated virtual environment. You can also install the [wheel](https://github.com/yokipan77-gif/pipeline-digest/releases/download/v3.0.0/pipeline_digest-3.0.0-py3-none-any.whl) from Releases.

```bash
git clone https://github.com/yokipan77-gif/pipeline-digest.git
cd pipeline-digest
python -m pip install .
pipeline-digest --demo --open
```

For media with captions, install `python -m pip install ".[media]"`. For speech recognition, install `python -m pip install ".[asr]"` instead. The first transcription may download model weights. See [GPU setup and offline use](docs/README.en.md#transcribe-a-recording).

```bash
pipeline-digest lecture.mp4 --captions lecture.vtt --open
pipeline-digest interview.mp3 --language en --model small --open
pipeline-digest --library output --open
```

Prefer a window? Launch `pipeline-digest-studio` with Tk installed. On Windows, the [source ZIP](https://github.com/yokipan77-gif/pipeline-digest/archive/refs/tags/v3.0.0.zip) includes `start.cmd` and `install.cmd`. The desktop interface supports English and Chinese.

**Upgrading from v2?** The repository, distribution and main commands have new names. The `fudan-digest` and `fudan-digest-studio` aliases remain available. [Read the migration notes](docs/MIGRATION.md).

## Choose where your data goes

- **Original excerpts** are the default. Your captions stay on your computer. `--mode transcript` produces a searchable transcript without study notes.
- **Local summaries** use `--mode local` with a model service on your machine. Check whether that service forwards requests elsewhere.
- **Cloud summaries** use `--mode ai` and send transcript text and section notes to the provider you configure. Requests may cost money.

Only process material you have permission to use. Reports and search indexes can contain full transcripts. Keep them private. Review pages contain no analytics. [Privacy and security](SECURITY.md) · [Validation and limitations](TEST.md)

## Community

[Ask a question](https://github.com/yokipan77-gif/pipeline-digest/discussions/new?category=q-a) · [Propose a collaboration](https://github.com/yokipan77-gif/pipeline-digest/discussions/new?category=general) · [Share a trial](https://github.com/yokipan77-gif/pipeline-digest/issues/new?template=trial.yml) · [Report a bug](https://github.com/yokipan77-gif/pipeline-digest/issues/new?template=bug.yml) · [Suggest a feature](https://github.com/yokipan77-gif/pipeline-digest/issues/new?template=feature.yml)

Contributions in English or Chinese are welcome. [Community guide](COMMUNITY.md) · [Contributing](CONTRIBUTING.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [Changelog](CHANGELOG.md)

Independent open-source project maintained by **Yoki** and contributors. [MIT license](LICENSE)
