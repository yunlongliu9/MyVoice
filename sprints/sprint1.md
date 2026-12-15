好，我们正式开始 **Sprint 1：本地部署 Qwen3-TTS 1.7B，并第一次克隆自己的声音。**

今天先跑通推理流程，暂时不涉及参数训练。

# Step 1：验证运行环境

进入刚刚创建的环境。

```bash
conda activate myvoice
```

然后执行：

```bash
python - <<'PY'
import mlx.core as mx
import mlx_audio
import mlx_whisper
import soundfile
import platform

print("Architecture:", platform.machine())
print("Device:", mx.default_device())
print("Metal available:", mx.metal.is_available())

a = mx.random.normal((2048, 2048))
b = a @ a
mx.eval(b)

print("Matrix multiplication successful!")
print("All dependencies loaded successfully!")
PY
```

### 为什么要做这一步？

我们需要确认：

- Python 运行在 ARM64 架构下。
- MLX 能够识别苹果 GPU。
- Metal 加速可用。
- GPU 能够正常执行矩阵运算。
- 相关依赖成功安装。

预期结果类似：

```text
Architecture: arm64
Device: Device(gpu, 0)
Metal available: True
Matrix multiplication successful!
All dependencies loaded successfully!
```

# Step 2：创建独立项目

我建议将声音模型作为独立项目，后续通过 API 接入 Simple-Zen。

```bash
cd ~/codes
mkdir -p MyVoice
cd MyVoice
```

创建项目目录。

```bash
mkdir -p data/{raw,processed,reference}
mkdir -p models/{base,adapters}
mkdir -p outputs/{zh,de,mixed}
mkdir -p src/{inference,training,preprocessing,evaluation}
```

各个目录的作用：

| 目录 | 用途 |
|---|---|
| `data/raw` | 每天录制的原始视频 |
| `data/processed` | 清洗后的声音训练数据 |
| `data/reference` | 参考声音 |
| `models/base` | 基础模型 |
| `models/adapters` | 个人微调权重 |
| `outputs` | 生成的声音 |
| `src/inference` | 模型推理 |
| `src/training` | 模型训练 |
| `src/preprocessing` | 数据预处理 |
| `src/evaluation` | 模型评估 |

# Step 3：下载并加载模型

我们直接使用这个模型：

[Qwen3-TTS-12Hz-1.7B-Base-bf16](https://huggingface.co/mlx-community/Qwen3-TTS-12Hz-1.7B-Base-bf16)

执行：

```bash
python - <<'PY'
from mlx_audio.tts.utils import load_model

model = load_model(
    "mlx-community/Qwen3-TTS-12Hz-1.7B-Base-bf16"
)

print("Model loaded successfully!")
print(type(model))
PY
```

首次执行会自动从 Hugging Face 下载模型，默认保存在本机缓存中。

这里我们选择的是支持个人声音克隆的 Base 版本。 [GitHub](https://github.com/Neywa-Labs/mlx-audio/blob/main/mlx_audio/tts/models/qwen3_tts/README.md?utm_source=chatgpt.com)

# Step 4：准备你的第一段录音

在下载模型的同时，你可以用手机或者 Mac 的语音备忘录录制下面两段话。

**中文录音：**

> 大家好，我是古城。今天我们一起来学习德语。在学习一门外语的时候，我认为最重要的事情就是坚持每天练习。

**德语录音：**

> Hallo zusammen, ich bin Yunlong. Heute möchte ich mit euch darüber sprechen, wie man im Alltag seine Deutschkenntnisse verbessern kann.

录音要求：

- 两段分别录制。
- 使用自然语速。
- 安静环境。
- 不加背景音乐。
- 尽量按照原文朗读，不要漏词。
- 保存为 `zh.m4a` 和 `de.m4a`。

放到：

```bash
~/codes/MyVoice/data/reference/
```

后续我们会做四组非常有意思的实验。

| 实验 | 参考声音 | 生成语言 |
|---|---|---|
| A | 你的中文 | 中文 |
| B | 你的中文 | 德语 |
| C | 你的德语 | 德语 |
| D | 你的德语 | 中文 |

我尤其想看看实验 B，模型能否在保留你个人音色的同时，生成比你目前发音更标准的德语。

**你先执行 Step 1 和 Step 3，把终端输出发给我。** 确认 GPU 和模型正常运行后，我们就开始第一次声音克隆。

对，**需要给模型提供录音对应的原文（Reference Transcript）**。

这正是我们接下来要做的事情。

而且我注意到你的文件是 `m4a`，没有问题，后续通过程序自动解码即可。

已经把m4a文件上传后,开始传原文


## 一、为什么需要原文？

Qwen3-TTS 声音克隆有三个核心输入：

| 参数 | 含义 | 作用 |
|---|---|---|
| `ref_audio` | 你的原始录音 | 提供音色、语速、韵律等信息 |
| `ref_text` | 录音对应的原文 | 提供参考音频的语言内容 |
| `text` | 希望模型朗读的新文本 | 指定生成内容 |

模型通过参考音频及其对应文本进行上下文学习（In-Context Learning）。

## 二、保存录音原文

如果你刚才完全按照我给你的三段话朗读，那么在项目根目录执行以下命令。

### 中文

```bash
cat > data/reference/zh.txt <<'EOF'
大家好，我是古城。今天我们一起来学习德语。在学习一门外语的时候，我认为最重要的事情就是坚持每天练习。
EOF
```

### 德语

```bash
cat > data/reference/de.txt <<'EOF'
Hallo zusammen, ich bin Yunlong. Heute möchte ich mit euch darüber sprechen, wie man im Alltag seine Deutschkenntnisse verbessern kann.
EOF
```

### 英语

```bash
cat > data/reference/en.txt <<'EOF'
Hello everyone, my name is Yunlong. Today, I would like to talk about how artificial intelligence is changing the way we work, learn, and communicate with each other.
EOF
```

最终目录如下：

```text
data/reference/
├── zh.m4a
├── zh.txt
├── de.m4a
├── de.txt
├── en.m4a
└── en.txt
```

**音频与文本必须尽可能准确对应。** 如果你实际朗读时改了某个单词，或者漏读了一句话，就按照实际录音修改文本。

## 三、以后每天都要手动提供原文吗？

不需要。

后续我们会引入已经安装的 `mlx-whisper`，自动完成语音转文字。

```mermaid
flowchart TD
    A["每日新增录音"] --> B["Whisper 自动识别"]
    B --> C["生成对应原文"]
    C --> D["文本校对"]
    D --> E["音频与文本配对"]
    E --> F["个人训练数据集"]
```

## 四、我们下一步要验证什么？

我们会使用这三组参考数据，分别生成三段你从未朗读过的新内容，验证模型的声音克隆能力。

目前仍属于零样本推理阶段，模型参数还没有更新。

**你刚才三段录音是完全按照我之前给你的原文读的吗？有没有临时修改内容？**

那就直接使用之前的原文。保存好三个 `.txt` 文件后，我们开始第一次声音克隆。

## Step 1：统一音频格式

由于你的文件是 M4A，我们先用 FFmpeg 自动生成模型使用的 WAV 文件，保留原始录音。

```bash
for lang in zh de en; do
    ffmpeg -loglevel error -i "data/reference/${lang}.m4a" \
    -ar 24000 -ac 1 -c:a pcm_s16le \
    "data/reference/${lang}.wav"
done
```

## Step 2：第一次克隆你的中文声音

直接在当前终端执行：

```bash
python - <<'PY'
from pathlib import Path
from mlx_audio.tts.utils import load_model
import soundfile as sf
import numpy as np

model = load_model(
    "mlx-community/Qwen3-TTS-12Hz-1.7B-Base-bf16"
)

ref_text = Path("data/reference/zh.txt").read_text(
    encoding="utf-8"
).strip()

results = list(model.generate(
    text="你好，这是我的第一个人工智能声音模型。以后，我将使用自己的声音，为大家讲解德语和人工智能。",
    ref_audio="data/reference/zh.wav",
    ref_text=ref_text,
))

audio = np.concatenate([
    np.asarray(result.audio).reshape(-1)
    for result in results
])

Path("outputs/zh").mkdir(parents=True, exist_ok=True)

sf.write("outputs/zh/test01.wav", audio, 24000)

print("Generation successful!")
PY
```

这段程序做了四件事：

1. 加载已经下载好的17亿参数模型。
2. 读取你的参考声音和原文。
3. 根据新的文本生成模仿你声音的音频。
4. 将生成结果保存到本地。

## Step 3：播放你的 AI 声音

```bash
afplay outputs/zh/test01.wav
```

## Step 4：评价生成效果

听完之后，我们从以下几个维度评价：

| 评价指标 | 满分 |
|---|---:|
| 音色像不像自己 | 10 |
| 语速是否自然 | 10 |
| 情绪是否自然 | 10 |
| 发音是否正确 | 10 |
| 是否存在机械感（越自然越高） | 10 |

**这是我们后续所有微调实验的 Baseline（基线）。**

先听听这个完全没有经过个人参数训练、仅仅参考了你十几秒录音的模型，究竟能把你的声音还原到什么程度。