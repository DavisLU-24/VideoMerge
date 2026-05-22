# VideoMergeApp（视频合并）

按**文件修改时间（mtime）从早到晚**排序，使用 FFmpeg **concat demuxer** 先无损拼接，再默认对成片做**仅音频**的增益（视频轨仍为 **`-c:v copy`**，音频重编码为 AAC 并应用 `volume` 滤镜）。可在界面勾选「不增强音量」回到全程 **`-c copy`**。以**图形界面**为主；根目录 **`main.py`** 为唯一入口（适合双击或快捷方式启动）。

## 环境要求

- Python 3.10+（仅源码运行时需要）
- [FFmpeg](https://ffmpeg.org/)：任选其一
  - **便携（推荐分发）**：将 `ffmpeg.exe`、`ffprobe.exe` 及依赖的 dll 放入程序目录下的 **`ffmpeg/`** 文件夹（开发时为项目根目录；打包后为 **exe 同级**）
  - **系统安装**：安装 FFmpeg 并加入 `PATH`

## 安装依赖

在项目根目录（与 `main.py` 同级）执行：

```bash
pip install -r requirements.txt
```

或开发/可编辑安装（含打包工具可选）：

```bash
pip install -e ".[dev]"
```

安装后也可在终端使用：

```bash
videomerge
```

## 运行（桌面使用）

1. 确保已 `pip install -r requirements.txt`
2. 在项目根目录双击运行 **`main.py`**（需已关联 Python），或在终端执行：

```bash
python main.py
```

将视频拖入窗口，或使用「添加文件 / 添加文件夹」；设置输出目录后点击「按修改时间合并」。合并过程中会显示**进度条与预计剩余时间**（基于 FFmpeg 进度与时长估算，仅供参考）。默认输出目录为项目下的 `output/`。

## 打包为 exe（可选）

安装开发依赖后，在项目根目录执行（示例）：

```bash
pyinstaller --noconsole --onefile --name VideoMergeApp --add-data "input;input" main.py
```

具体参数请按你的环境调整；生成的 exe 可放到 **`dist/`** 目录分发。

### 便携包分发（推荐）

将以下内容打成 zip 发给他人，**无需在对方电脑安装 Python 或配置 PATH**：

```text
VideoMergeApp/
  VideoMergeApp.exe          ← pyinstaller 生成
  ffmpeg/
    ffmpeg.exe
    ffprobe.exe
    （以及同目录下的其它 dll）
```

从 [FFmpeg 官网](https://ffmpeg.org/download.html) 下载 Windows 构建，解压后将其 **`bin`** 目录中的文件复制到 `ffmpeg/` 即可。

## 合并后转文字（远程 API）

勾选 **「合并后转文字」** 后，合并成功会在**独立子进程**中：用本机 `ffmpeg` 提取音频 → 调用远程识别 → 生成 **同名 `.txt`**。可选 **`.srt` 软字幕**（默认关闭，不重新编码视频）。转写与新的合并任务可并行。

**耗时参考**：10 分钟成片约 1～5 分钟（云端处理，视队列与网络而定）。

### 腾讯云 ASR（推荐）

1. 在 [腾讯云 CAM](https://console.cloud.tencent.com/cam/capi) 创建 **SecretId / SecretKey**。
2. 界面 **「转写 API 设置…」** → 选择 **腾讯云 ASR** → 填写密钥并保存。
3. 使用录音文件识别 API（`CreateRecTask`），每月约有 **10 小时** 免费额度（以控制台为准）。
4. 超长音频会自动分段上传（单段 Base64 限制 5MB）。

### OpenAI 兼容 Whisper（可选）

在设置中切换提供商，填写 `api_base` 与 `api_key`（中转平台亦可）。两种提供商的密钥会分别记忆。

**注意**：音频会上传至第三方；`stt_config.json` 勿提交到 Git。

## 关于合并与音量增强

- **第一段 concat** 仍要求各段编码/容器在「无损拼接」意义下兼容，否则阶段 A 会失败。
- **默认音量增强**（可在界面关闭）：阶段 B 仅重编码音频，视频为 copy；若增强失败或无音轨，会自动回退为阶段 A 的合并结果（不丢文件）。增强幅度由 `app/core/config.py` 中的 `DEFAULT_AUDIO_GAIN_DB` 控制（默认约 6 dB）。
- 程序会优先使用 **`ffmpeg/`** 目录下的 **`ffmpeg`** / **`ffprobe`**，否则使用系统 PATH。若探测失败，仍会尝试增强并在失败时回退。

## 开发

```bash
pip install -e ".[dev]"
pytest
```

## 目录说明

| 路径 | 说明 |
|------|------|
| `main.py` | 程序入口 |
| `app/core/` | 扫描、合并、配置（与界面无关） |
| `app/gui/` | 窗口、控件、控制器 |
| `app/utils/` | 路径解析、日志与子进程 |
| `input/` / `output/` | 默认输入、输出目录 |
| `dist/` | 建议存放打包产物 |
