# Pipeline Digest

**把网课、讲座、教程和访谈整理成可搜索、可回听的离线笔记。** 搜索一句话，点时间回到原录音，收藏有用的段落，导出自己的复习单。

[在线试用](https://yokipan77-gif.github.io/pipeline-digest/?lang=zh) · [17 秒演示](https://github.com/yokipan77-gif/pipeline-digest/releases/download/v3.0.0/quickstart.mp4) · [下载正式版](https://github.com/yokipan77-gif/pipeline-digest/releases/tag/v3.0.0) · [使用手册](USAGE.md) · [English](README.md) · [社区交流](https://github.com/yokipan77-gif/pipeline-digest/discussions) · [试用反馈](https://github.com/yokipan77-gif/pipeline-digest/issues/new?template=trial.yml)

## 先试一节虚构短课

[打开中文复习页](https://yokipan77-gif.github.io/pipeline-digest/showcase/preview.html)或[下载单文件](https://github.com/yokipan77-gif/pipeline-digest/releases/download/v3.0.0/preview.html)，无需安装、注册或配置模型。按 `/` 搜索「权重」，点击时间阅读前后文，再点书签，将需要的原句导出到 `review.txt`。示例没有音频，处理自己的录音后可直接回听。

[![章节导航、课堂重点和可核对的原文](docs/assets/readme-hero.png)](https://yokipan77-gif.github.io/pipeline-digest/showcase/preview.html)

[四段操作录屏](docs/DEMOS.md) · [查看本机 Qwen3 4B 实跑结果](https://yokipan77-gif.github.io/pipeline-digest/showcase/qwen3-4b.html) · [与原文对照](src/sample/transcript.json)

## 选择一种起点

| 手边的材料 | 处理方式 |
| --- | --- |
| 字幕、带时间的转写 JSON | Python 3.10+ 即可，无需登录或模型 |
| 视频或音频与配套字幕 | 只抽取音轨，按已有字幕时间回听，跳过 Whisper |
| 没有字幕的音视频 | 本机 GPU 或 CPU 运行 faster-whisper |
| 获准访问的 HTTPS 媒体直链 | 下载完整音视频文件后处理，支持配套字幕 |
| 一组录音或字幕 | 文件夹批处理，生成课程索引和可选的跨课检索页 |

如需处理复旦网课，另见[复旦 icourse 接入示例](docs/integrations/fudan-icourse.md)。其他输入无需校园账号、校园网络或自动化浏览器。普通视频网页、受保护的流和播放列表不在直链支持范围内。

## 安装与运行

**Windows 桌面**　安装带 Tk 的 Python 后，[下载并解压源码](https://github.com/yokipan77-gif/pipeline-digest/archive/refs/tags/v3.0.0.zip)。双击 `start.cmd` 体验示例和字幕导入。要处理音视频，可以先用 `install.cmd` 安装依赖。桌面支持中英文切换。

**命令行**　在已激活的 Python 虚拟环境中执行以下命令。

```bash
git clone https://github.com/yokipan77-gif/pipeline-digest.git
cd pipeline-digest
python -m pip install .
pipeline-digest --demo --output-language zh --open
```

字幕可直接导入。有音视频和配套字幕时，可安装 `python -m pip install ".[media]"`。还需要语音识别时，安装 `python -m pip install ".[asr]"`。首次转写可能下载模型。

```bash
pipeline-digest lesson.srt --output-language zh --open
pipeline-digest talk.mp4 --captions talk.vtt --output-language zh --open
pipeline-digest lecture.mp4 --model small --language zh --output-language zh --open
pipeline-digest --library output --output-language zh --open
```

新命令默认自动识别录音语种，生成英文笔记。长期使用中文可在 `config.json` 设置 `"output_language": "zh"`。原 `fudan-digest` 和 `python -m src.pipeline` 保留中文默认值。[从旧版升级](docs/MIGRATION.md)

## 数据与参与方式

默认在本机摘录原句。`--mode local` 使用本机大模型服务，请确认它的转发策略。`--mode ai` 会把转写文本和分段笔记发给指定云端服务，可能计费。处理与分享前确认有权使用这些材料。报告和检索页可能包含完整逐字稿，请妥善保管。

[提问](https://github.com/yokipan77-gif/pipeline-digest/discussions/new?category=q-a) · [合作提议](https://github.com/yokipan77-gif/pipeline-digest/discussions/new?category=general) · [反馈问题](https://github.com/yokipan77-gif/pipeline-digest/issues/new?template=bug.yml) · [建议功能](https://github.com/yokipan77-gif/pipeline-digest/issues/new?template=feature.yml) · [参与贡献](CONTRIBUTING.md)

[实测和限制](TEST.md) · [隐私说明](SECURITY.md) · [社区指南](COMMUNITY.md) · [版本记录](CHANGELOG.md)

**Yoki 与贡献者维护的独立开源项目**　[MIT License](LICENSE)
