# Muse 访谈剪辑 · macOS

固定主持人、红棕背景和单机位，画外女生提问，男生作答。片长 30 秒，建议在第 22 秒说完，最后 8 秒慢放微笑。仓库内有主持人参考图、提示词和《爸，我妈呢？》时间轴示例，不含原片、成片、音乐或账号凭据。

**[查看《爸，我妈呢？》逐秒剪辑表和 Mac 复现命令](TIMELINE.md)** · 0 秒前奏，12.50 秒主段淡入，22 秒高潮和慢笑，30 秒结束。

![主持人参考图](host.png)

## 1. 准备环境

在 Apple Silicon Mac 上测试。先安装 [uv](https://docs.astral.sh/uv/getting-started/installation/)，在仓库目录运行以下命令。uv 会准备 Python 3.12 和 FFmpeg 依赖。字体使用 macOS 自带的宋体和冬青黑体。

```sh
uv sync --locked
mkdir -p local
cp -n prompt.txt local/prompt.txt
```

## 2. 生成或导入原片

生成需要另行安装并启动 Muse4AI 桌面端，登录账号，开启本机 API（端口 47821）和图片转视频。脚本优先使用环境变量 `MUSE_API_KEY`（只填密钥，不加 Bearer），也支持已有的 `~/.codex/config.toml` 中的 `mcp_servers.muse4ai.http_headers`。不要把密钥写入仓库。在 macOS 默认 zsh 中可以用以下方式临时输入。

```zsh
read -rs 'MUSE_API_KEY?Muse4AI key: '
export MUSE_API_KEY
```

编辑 `local/prompt.txt`，每次只换回答。选一句家里人平时会说的话，加一个具体动作，结尾留给表情。运行以下命令会将参考图和提示词发给 Muse，消耗账号额度。

```sh
uv run generate.py
```

相同图片和提示词复用本地任务记录。中断后用同一命令继续查询，勿删除 local 下的任务 JSON。若显示未返回文件，先在 Muse 原会话查看延迟附件，手动保存到 local 即可。不要反复提交。生成时长和角色表现以实际视频为准。

已有原片可跳过生成。下文用 `local/take.mp4` 代表下载的文件，替换成脚本输出的文件名即可。先确认画面、角色分工和普通话，原片太短或台词说错时先换素材。

## 3. 校对字幕和剪辑点

```sh
uv run edit.py local/take.mp4 --draft --config local/take.json
```

首次转写会下载 Whisper base 模型，之后在本机识别。也可用 WHISPER_MODEL 指向本地 faster-whisper 模型。命令输出逐词时间，生成字幕草稿，不覆盖已有配置。对照 example.json 编辑草稿，所有时间单位均为秒。

- title 是片头到结尾一直显示的标题。cues 每行依次是成片起点、终点和字幕，第一条为女声提问。
- smile 是原片中说完最后一个字、准备开始慢放的位置。其后的原声会静音，避免笑声失真。
- cuts 是需要剪除的原片空白区间。只剪静音，按时间排列，修改后将后续字幕提前相应秒数。没有空白可剪就保留空列表。
- 示例在原片 24.5 秒开始慢放，先剪掉 2.5 秒空白，因此成片第 22 秒进入慢笑。新素材需要重新核对时间。

- speed_windows 可选，按原片时间填写。设置后保留画面连续性，通过局部加速压缩空白。未设置时音画同步切除。

## 4. 输出视频

```sh
uv run edit.py local/take.mp4 --config local/take.json --out local/preview.mp4
```

加音乐时，使用自己有权使用的本地音频。--beat 指音乐文件中高潮所在的秒数，脚本会将它对齐微笑起点，在对白时降低音量。下例需要音乐至少 30 秒，高潮在第 22 秒，成片对白长 22 秒。

```sh
uv run edit.py local/take.mp4 --config local/take.json --music local/music.wav --beat 22 --out local/publish.mp4
```

输出 720×1280、24 fps、H.264/AAC。每次导出会核对 720 帧和音频时长，已有输出不会被覆盖。发布前请完整试听，核对字幕、口型及音乐切点。脚本不会自动发布。
