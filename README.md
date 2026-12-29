# Pipeline Digest · 录音笔记

把录音、视频和字幕变成可搜索的离线笔记。找到一句话，按时间回听原声，收藏重点，导出复习单。

[在线试用](https://yokipan77-gif.github.io/pipeline-digest/) · [下载源码](https://github.com/yokipan77-gif/pipeline-digest/archive/refs/heads/main.zip) · [中文手册](docs/USAGE.md) · [English](docs/README.en.md)

[![搜索示例课堂中的“权重”，点击时间戳查看上下文](docs/assets/preview-zh.png)](https://yokipan77-gif.github.io/pipeline-digest/)

## 快速开始

安装 Python 3.10 或以上版本。示例和字幕导入只用标准库，无需账号或模型。

```bash
git clone https://github.com/yokipan77-gif/pipeline-digest.git
cd pipeline-digest
python -m src.pipeline --demo --open
```

在示例笔记里按 `/` 搜索 `60%`，打开 **08:32**，看看为什么改变权重会让比较结果反转。示例只有文字，导入自己的音视频后可以回听。

| 手边的材料 | 在项目根目录运行 |
| --- | --- |
| 已有字幕 | `python -m src.pipeline lesson.srt --open` |
| 视频和同步字幕 | 安装 [media](docs/USAGE.md#setup) 后运行 `python -m src.pipeline talk.mp4 --captions talk.vtt --open` |
| 只有录音 | 安装 [asr](docs/USAGE.md#setup) 后运行 `python -m src.pipeline talk.mp3 --language auto --open` |

Windows 用户也可双击 [scripts/start.cmd](scripts/start.cmd) 打开桌面版。默认在本机摘录原文。选择云端 AI 会将文本发送给指定服务。

## 核心代码

| 模块 | 职责 |
| --- | --- |
| [pipeline.py](src/pipeline.py) · [studio.py](src/studio.py) | 命令行与桌面入口 |
| [jobs.py](src/jobs.py) · [batch.py](src/batch.py) | 任务调度、缓存与断点续跑 |
| [transcribe.py](src/transcribe.py) · [transcript.py](src/transcript.py) | 本机语音识别、字幕解析与时间对齐 |
| [summarize.py](src/summarize.py) · [llm.py](src/llm.py) | 原文摘录、复习题与可选模型摘要 |
| [render_html.py](src/render_html.py) · [library.py](src/library.py) | 离线笔记与跨课检索 |

[架构与数据流](docs/ARCHITECTURE.md) · [测试](docs/TEST.md) · [参与开发](.github/CONTRIBUTING.md) · [隐私](.github/SECURITY.md) · [MIT 许可](LICENSE)
