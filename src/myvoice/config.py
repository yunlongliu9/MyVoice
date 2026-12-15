from pathlib import Path

MODEL = "mlx-community/Qwen3-TTS-12Hz-1.7B-Base-bf16"
TEST = {
    "de": "Robert arbeitet als Lehrer an einer berühmten Universität. Er spricht sehr gut Deutsch und erklärt seinen Schülern, warum die richtige Aussprache besonders wichtig ist.",
    "zh": "今天我们一起练习德语发音，听听这个句子里的几个词有什么区别。",
    "en": "Today we will explore how artificial intelligence is changing the way we learn.",
}
root = Path("data/reference")
db = Path("data/scanned.json")
inbox = Path("data/text")
ledger = Path("data/narrated.json")
