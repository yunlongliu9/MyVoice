"""Run from ~/codes/MyVoice with the myvoice environment active."""
import argparse, fcntl, hashlib, subprocess, time, wave
from pathlib import Path
from functools import lru_cache

MODEL = 'mlx-community/Qwen3-TTS-12Hz-1.7B-Base-bf16'
TEST = {
    'de': 'Robert arbeitet als Lehrer an einer berühmten Universität. Er spricht sehr gut Deutsch und erklärt seinen Schülern, warum die richtige Aussprache besonders wichtig ist.',
    'zh': '今天我们一起练习德语发音，听听这个句子里的几个词有什么区别。',
    'en': 'Today we will explore how artificial intelligence is changing the way we learn.'
}
EXT = '.m4a .mp3 .flac .aac .mp4 .mov .wav'.split()
ROOT = Path.cwd()
OUT = ROOT / 'outputs' / 'auto'
CACHE = OUT / '.cache'

def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def files():
    for folder in ('reference', 'raw'):
        base = ROOT / 'data' / folder
        base.mkdir(parents=True, exist_ok=True)
        chosen = {}
        for p in base.rglob('*'):
            ext = p.suffix.lower()
            if p.is_file() and not p.name.startswith('.') and ext in EXT:
                key = p.with_suffix('')
                if key not in chosen or EXT.index(ext) < EXT.index(chosen[key].suffix.lower()):
                    chosen[key] = p
        yield from sorted(chosen.values())

@lru_cache(maxsize=1)
def model():
    from mlx_audio.tts.utils import load_model
    return load_model(MODEL)

def synth(wav, transcript, test, dest):
    import mlx.core as mx
    import numpy as np
    import soundfile as sf
    m = model()
    mx.random.seed(42)
    chunks = list(m.generate(text=test, ref_audio=str(wav), ref_text=transcript))
    audio = np.concatenate([np.asarray(c.audio).reshape(-1) for c in chunks])
    if not audio.size or not np.isfinite(audio).all():
        raise ValueError('生成结果无效')
    tmp = dest.with_suffix('.part.wav')
    sf.write(tmp, audio, getattr(chunks[0], 'sample_rate', None) or 24000)
    tmp.replace(dest)

def process(p, play):
    lang = next((k for k in TEST if p.stem.lower().startswith(k)), 'de')
    key = digest(p)
    wav = CACHE / (key + '.wav')
    if not wav.exists():
        tmp = wav.with_suffix('.part.wav')
        subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-i',str(p),'-vn',
                        '-ac','1','-ar','24000','-c:a','pcm_s16le',str(tmp)], check=True)
        tmp.replace(wav)
    with wave.open(str(wav)) as f:
        seconds = f.getnframes()/f.getframerate()
    if not 1 <= seconds <= 60:
        raise ValueError(f'{seconds:.1f} 秒，当前仅处理 1–60 秒的单段参考音频，请先截取一段')
    txt = p.with_suffix('.txt')
    if not txt.exists():
        txt = CACHE / (key + '.' + lang + '.txt')
        if not txt.exists():
            import mlx_whisper
            text = mlx_whisper.transcribe(str(wav),language=lang)['text'].strip()
            if not text:
                raise ValueError('没有识别到文字')
            txt.write_text(text, encoding='utf8')
            print('自动转写（可在录音旁放同名 txt 校正）', text, flush=True)
    text = txt.read_text(encoding='utf-8-sig').strip()
    if not text:
        raise ValueError('原文为空')
    version = hashlib.sha256(repr((key,text,TEST[lang],MODEL)).encode()).hexdigest()[:12]
    dest = OUT / lang / (p.stem + '-' + version + '.wav')
    if dest.exists():
        return
    print('生成中',p.name,round(seconds,1),'秒',flush=True)
    dest.parent.mkdir(parents=True,exist_ok=True)
    synth(wav,text,TEST[lang],dest)
    dest.with_suffix('.txt').write_text(text,encoding='utf8')
    print('完成',dest,flush=True)
    if play:
        subprocess.run(['afplay',str(dest)],check=False)

def signature(p):
    return tuple((q.stat().st_size,q.stat().st_mtime_ns) if q.exists() else None
                 for q in (p,p.with_suffix('.txt')))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--once',action='store_true')
    parser.add_argument('--play',action='store_true')
    args = parser.parse_args()
    if not (ROOT/'data/reference').is_dir():
        parser.error('请先 cd ~/codes/MyVoice')
    CACHE.mkdir(parents=True,exist_ok=True)
    lock = (CACHE/'watch.lock').open('a')
    try:
        fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        parser.error('已经有一个扫描程序在运行')
    print('扫描 data/reference 和 data/raw，Ctrl+C 停止',flush=True)
    seen, pending = {}, {}
    while True:
        for p in files():
            try:
                sig = signature(p)
                if seen.get(p)==sig:
                    continue
                if not args.once and pending.get(p)!=sig:
                    pending[p]=sig
                    continue
                seen[p]=sig
                process(p,args.play)
            except Exception as e:
                print('处理失败，修改文件或重启后重试',p.name,repr(e),flush=True)
        if args.once:
            return
        time.sleep(4)

if __name__=='__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('已停止')
