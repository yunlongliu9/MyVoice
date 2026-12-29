# MyVoice 模块版

适用于 Apple Silicon、Python 3.11+ 和 FFmpeg。在仓库根目录执行下列命令。保留 data、output 和旧版 outputs。请勿同时运行旧监听程序。

在 myvoice 环境中执行以下命令。已有环境只缺语言检测器时可单独安装 lingua-language-detector。

```bash
"$CONDA_PREFIX/bin/python" -m pip install -r requirements-myvoice.txt
chmod +x start.sh
./start.sh --check
./start.sh --preview
./start.sh
```

- data/reference 递归导入录音。同名 TXT 优先，缺少时使用 Whisper。加 --require-text 可禁止自动转写。
- data/text 递归读取 UTF-8 文稿。--preview 仍会导入参考录音，只预览待生成文稿的语言与选声。--test 额外生成参考音试听。
- output/YYYY-MM-DD 保存 WAV，同日重名自动编号。data/scanned.json 和 data/narrated.json 追踪导入及配音。不要提交个人录音与文稿到公开仓库。
- 选声优先根目录 de、zh、en 同名样本，时长 1–60 秒。文稿按句检测，含汉字的句子采用中文参考，短句可能误判。新增参考不会触发全部历史文稿重新生成。
- start.sh 专管启动。src/myvoice 内 __main__ 负责调度，config 为配置，storage 保存历史和分配路径，references 扫描与选声，audio 转码转写，language 断句识别，synthesis 推理拼接，samples 试听，narration 配音，check 检查依赖。
- 运行测试用 PYTHONPATH=src "$CONDA_PREFIX/bin/python" -m unittest discover -s tests 。测试使用真实 FFmpeg 和 Lingua，模拟语音合成。

## 运行示例

```bash
mkdir -p data/text
echo 'Heute lernen wir gemeinsam Deutsch.' > data/text/example.txt
./start.sh --preview
./start.sh
```

程序按句选择中、德、英参考录音，使用 Qwen3-TTS Base 进行本地推理。录音导入不会更新模型权重。缺少语言识别依赖时，使用当前 Python 安装。

```bash
./start.sh --install-lingua
./start.sh --check
```

## 版本管理

项目忽略新录音、文稿、权重与输出目录。Git 仍会跟踪先前提交过的文件。提交前运行 `git status --short` 和 `git diff --cached --name-only`，只暂存需要的代码文件。仅使用获得授权的声音素材。

## 句内指定语言

在 data/text 的 UTF-8 文稿中可按片段指定语言。

```text
今天学习 [de]stellen[/de]，意思是放置。
[de]Ich stelle das Glas auf den Tisch.[/de]
英语里可以说 [en]put[/en]。
```

[zh]、[de]、[en] 需要配对且不能嵌套。未标记部分继续自动判断，含汉字的片段优先中文。程序去掉标签，分别选择参考声音，向模型传递对应的 lang_code，再拼接结果。分段之间有短暂停顿，建议完整例句整体标注。使用 ./start.sh --preview 查看待生成文稿的分段。已归档的旧文稿修改标签后才会重新生成。

## 多角色对话

在仓库根目录运行。对话稿放在 `data/text` **之外**，例如 `data/calls/call.txt`，避免被普通旁白扫描。UTF-8，每个非空行是一条字幕，用半角或全角冒号分开角色和纯台词。角色名不送入模型。语言由参考音决定，不使用行内标签。

```text
Frau Lode: Guten Tag.
Jimmy: Könnte ich den Kurs wechseln?
Frau Lode: Ja, gerne.
```

同目录创建 `call.voices.json`。使用两份不同的参考音时：

```json
{"Jimmy": "de", "Frau Lode": "de/lode"}
```

上例使用 `data/reference/de.wav` 和 `data/reference/de/lode.wav`，各配同名 TXT 原文。字符串为相对 data/reference 的样本名，不含扩展名。请使用获授权的 1–60 秒样本，用 de、en 或 zh 文件名或目录标记语言。缺失映射、重复使用同一参考音会中止。

也可以直接复用已录好的某些角色，无需克隆。以下配置让 Jimmy 使用本地模型，Frau Lode 直接插入录音：

```json
{"Jimmy": "de", "Frau Lode": {"clips": "Lode"}}
```

录音相对于 TXT 所在目录，按**全剧非空行**从 001 编号。上例需要 Lode/001.wav、Lode/003.wav（每句也可用 MP3，不能同时有两个版本）。改稿后请同步检查编号和内容。全部使用录音时无需模型。

```bash
./start.sh --dialogue data/calls/call.txt --preview
./start.sh --dialogue data/calls/call.txt
```

预览验证映射与文件名，若有参考音会先导入。正式执行只生成指定对话，每次新建一套文件，跳过同名输出编号。需要带 libmp3lame 的 FFmpeg。输出在 output/YYYY-MM-DD，含 24 kHz 单声道 WAV、128 kbps MP3、SRT、JSON。每句间隔 180 ms。JSON 的 duration_ms 和 cues 中的 start_ms、end_ms 按实际 PCM 采样数计，包含片段内部静音，适合按句切换画面。与普通旁白的历史记录独立。

## 按 SRT 给视频配音

需要 ffmpeg、ffprobe 和原有参考声音。将 Deutsch13.mp4 与 Deutsch13-Timing.srt 放在同一目录，也支持 Deutsch13.srt，两种字幕只留一份。无需 TXT 和旧 WAV。

```bash
./start.sh --video ~/Downloads/Deutsch13.mp4 --preview
./start.sh --video ~/Downloads/Deutsch13.mp4
```

也可以把配套文件放进 data/video 后执行 ./start.sh --video。目录模式处理该层全部小写 .mp4。每次运行重新合成，在 output/YYYY-MM-DD 生成独立的 -dubbed.wav 和 -dubbed.mp4，保留原视频，成片音轨仅含新旁白。预览仍会导入参考音。

每条字幕是一段朗读正文。默认无汉字按德语，有汉字按中文。英语及混合语言请显式标注各段 [en]...[/en]、[de]...[/de]、[zh]...[/zh]。使用 UTF-8 编号 SRT，时间不得重叠或超过视频时长。短段补静音，超长段用 atempo 最多加速到 1.5 倍，仍超时会报出段号并停止，不截断语句。不要同时运行其他配音进程。
