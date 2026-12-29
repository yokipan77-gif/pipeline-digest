# Fudan icourse · 复旦网课接入示例

[Pipeline Digest](../../README.md) · [中文手册](../USAGE.md) · [Privacy](../../.github/SECURITY.md)

Fudan icourse is one optional source. The first version of Pipeline Digest was built for this workflow. The project is independent of Fudan University. Files, subtitles and direct HTTPS media use the shared processing pipeline without a campus account.

Use this integration only for recordings you are entitled to access, download and transcribe. Install the browser and speech extras from the checkout, then substitute your own authorized playback URL or course ID.

```bash
python -m pip install ".[asr,browser]"
pipeline-digest "https://icourse.fudan.edu.cn/livingroom?course_id=COURSE_ID&sub_id=SUB_ID" --language zh --output-language zh --open
pipeline-digest --course-id COURSE_ID --list
pipeline-digest --course-id COURSE_ID --all --limit 2 --output-language zh
```

Sign in normally in the separate browser window. Keep the tab on the selected recording. You may need campus networking. Chrome is the default. Use `--browser msedge` for Edge, or install Playwright Chromium before choosing `--browser chromium`. No cookie export is needed. When a session expires or the platform changes, use an authorized local export if available.

## 中文操作

本项目最初用于复旦 icourse，现将它作为独立接入示例。使用前确认允许下载、转写和整理。按要求连接校园网或校园 VPN。用实际回放链接替换上面的占位符，不要公开地址中的参数。

1. 在桌面端选择复旦 icourse 单节链接或整门课 ID，也可以使用上面的命令。
2. 在程序打开的专用窗口正常登录，需要时点击播放。任务结束前保留当前标签页。
3. 用 `--list` 查看目录，用 `--all --limit 2` 先试两节。语音识别和笔记语言分别由 `--language` 和 `--output-language` 指定。
4. 如果平台限制读取、只提供直播或保护流，请使用平台允许导出的本地文件或已有字幕。

无需导出 Cookie。不要把登录状态、签名链接、真实课程内容或个人信息发到公开反馈区。测试使用模拟页面，实际可用性取决于平台和账号授权。[更多设置](../USAGE.md#icourse-课程回放)
