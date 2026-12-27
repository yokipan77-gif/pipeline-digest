"""Static copy for the desktop controls. Pairs are English, then Chinese."""

SOURCES = {
    "--input": ("Recording or captions", "本地文件 / 字幕"),
    "--url": ("Direct HTTPS media URL", "HTTPS 媒体直链"),
    "--folder": ("Folder of files", "批量处理文件夹"),
    "--resume": ("Resume a lesson", "从笔记目录续跑"),
    "--render": ("Refresh an existing report", "重新排版已有笔记"),
    "--library": ("Search across lessons", "创建跨课检索页"),
    "--migrate": ("Upgrade v1 notes", "复制升级 v1 笔记"),
    "": ("Fudan icourse · Replay URL", "复旦 icourse 单节链接"),
    "--course-id": ("Fudan icourse · Course ID", "复旦 icourse 整门课 ID"),
}
MODES = {
    "extractive": ("Local excerpts", "原文摘录（本机）"),
    "transcript": ("Transcript only", "仅转写（本机）"),
    "local": ("Local AI", "本机大模型"),
    "ai": ("Cloud AI", "云端 AI"),
}
STATUS = {
    "ready": ("Ready", "准备就绪"),
    "running": ("Processing…", "正在处理…"),
    "stopping": ("Stopping after the current operation finishes…", "正在停止，等待当前操作结束…"),
    "stopped": ("Stopped. Run again to resume.", "已停止，可重新运行续跑。"),
    "error": ("Processing failed", "处理失败"),
    "warning": ("Check the log for details", "请检查日志提示"),
    "done": ("Done", "已完成"),
}
NOTICES = {
    "extractive": (
        "Select original passages and build quizzes locally. The first transcription may download Whisper.",
        "在本机选择原句并生成填空题。首次转写可能需要下载 Whisper 模型。",
    ),
    "transcript": (
        "Create a searchable transcript and subtitles locally. The first run may download Whisper.",
        "在本机生成可检索的逐字稿和字幕。首次转写可能需要下载模型。",
    ),
    "local": (
        "Your local model service receives the transcript and notes. Check its forwarding settings before use.",
        "转写和笔记将交给本机模型服务。请先启动服务并确认它的数据转发设置。",
    ),
    "ai": (
        "The cloud provider receives the transcript and notes. Charges may apply. Check your permission to share.",
        "转写和笔记将发送至云端模型，可能产生费用。请确认内容允许外发。",
    ),
    "--library": (
        "The offline library contains full transcripts. Keep the file private.",
        "生成的离线索引包含各节逐字稿全文，请妥善保管。",
    ),
    "--render": (
        "Rebuild the report from existing notes and transcripts without model requests.",
        "使用已有摘要和逐字稿，无需调用模型。",
    ),
}
HINTS = {
    "--input": ("Video, audio, SRT, VTT or transcript JSON", "音视频、SRT、VTT 或转写 JSON"),
    "--url": ("Use an authorized direct media link.", "使用已获授权的媒体文件直链"),
    "--folder": ("Only files directly inside this folder", "只读取第一层文件，不进入子目录"),
    "--library": ("Select the parent folder of your lessons.", "选择包含多个单节笔记的上级目录"),
    "": ("Optional · Paste a Fudan replay page URL.", "可选接入 · 粘贴复旦回放页完整地址"),
    "--course-id": ("Optional · All available Fudan course replays", "可选接入 · 整门课的全部可用录像"),
}
OPTIONS = {
    "language": ("Speech language (en / zh / auto)", "语音识别（zh / en / auto）"),
    "output_language": ("Notes language (en / zh)", "笔记语言（zh / en）"),
    "words": ("Terms, separated by commas", "课程术语（逗号分隔）"),
    "limit": ("Batch size limit", "批量处理前几项"),
    "local_model": ("Local chat model", "本机聊天模型"),
    "cloud_model": ("Cloud chat model", "云端聊天模型"),
}
