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
