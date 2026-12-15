#!/bin/bash
set -eu
cd "$(dirname "$0")"
if [ "${CONDA_DEFAULT_ENV:-}" != myvoice ] && command -v conda >/dev/null; then
    source "$(conda info --base)/etc/profile.d/conda.sh"
    conda activate myvoice
fi
python3 - "$@" <<'PY'
from pathlib import Path
from datetime import date
import argparse, os, fcntl, hashlib, subprocess, json, tempfile, wave, shutil
from functools import lru_cache
MODEL = 'mlx-community/Qwen3-TTS-12Hz-1.7B-Base-bf16'
TEST = {
    'de': 'Robert arbeitet als Lehrer an einer berühmten Universität. Er spricht sehr gut Deutsch und erklärt seinen Schülern, warum die richtige Aussprache besonders wichtig ist.',
    'zh': '今天我们一起练习德语发音，听听这个句子里的几个词有什么区别。',
    'en': 'Today we will explore how artificial intelligence is changing the way we learn.'
}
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

cli = argparse.ArgumentParser(description='MyVoice 单次增量导入')
cli.add_argument('--test', action='store_true',help='为缺少试听结果的样本生成测试音频')
cli.add_argument('--require-text', action='store_true',help='缺少原文时等待，不使用 Whisper')
args = cli.parse_args()
root = Path('data/reference')
root.mkdir(parents=True,exist_ok=True)
db = Path('data/scanned.json')
lock = Path('data/.start.lock').open('a')
try:
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    raise SystemExit('已有导入任务在运行')
records = json.loads(db.read_text('utf8')) if db.exists() else {}
def save():
    tmp = db.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n','utf8')
    tmp.replace(db)

def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
def identity(p,t):
    return sha(p)+':'+(sha(t) if t else 'auto')
def language(p):
    for part in reversed(p.relative_to(root).parts):
        for lang in TEST:
            if part.lower().startswith(lang):
                return lang
    return None

def prepare(p,t,key,base):
    lang = language(p)
    base.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base.parent) as folder:
        wav = Path(folder)/'clip.wav'
        subprocess.run(['ffmpeg','-nostdin','-v','error','-i',str(p),'-vn',
                        '-ac','1','-ar','24000','-c:a','pcm_s16le',str(wav)],check=True)
        with wave.open(str(wav)) as f:
            seconds = f.getnframes()/f.getframerate()
        if not seconds:
            raise ValueError('音频为空')
        if t:
            text = t.read_text('utf-8-sig').strip()
        else:
            if args.require_text:
                raise ValueError('等待同名 TXT')
            import mlx_whisper
            result = mlx_whisper.transcribe(str(wav),**({'language':lang} if lang else {}))
            text = result['text'].strip()
            lang = lang or result.get('language')
        if not text:
            raise ValueError('文本为空')
        if identity(p,t)!=key:
            raise ValueError('导入期间文件变动，请重试')
        txt = Path(folder)/'clip.txt'
        txt.write_text(text+'\n','utf8')
        wav.replace(Path(str(base)+'.wav'))
        txt.replace(Path(str(base)+'.txt'))
    return dict(key=key,seconds=round(seconds,3),lang=lang,source='manual' if t else 'whisper')

priority = ['.m4a','.mp3','.flac','.aac','.mp4','.mov','.wav']
audio, texts = {}, {}
for p in sorted(root.rglob('*')):
    if not p.is_file() or p.is_symlink() or any(x.startswith('.') for x in p.relative_to(root).parts):
        continue
    ext = p.suffix.lower()
    name = str(p.relative_to(root).with_suffix(''))
    if ext=='.txt':
        texts[name]=p
    elif ext in priority:
        if name not in audio or priority.index(ext)<priority.index(audio[name].suffix.lower()):
            audio[name]=p
jobs,done = {},set()
errors=0
for name,p in audio.items():
    try:
        t = texts.get(name)
        key = identity(p,t)
        base = Path('data/processed')/name
        jobs[name]=(p,t,key,base)
        if records.get(name,{}).get('key')==key and all(Path(str(base)+s).is_file() for s in ('.wav','.txt')):
            done.add(name)
    except OSError as e:
        errors+=1
        print('读取失败',name,e)
pending = set(jobs)-done
print(f'发现 {len(audio)} 组，跳过 {len(done)} 组，待处理 {len(pending)} 组',flush=True)
for name in sorted(pending):
    try:
        record=prepare(*jobs[name])
        records[name]=record
        save()
        done.add(name)
        print('已导入',name,record['source'],flush=True)
    except Exception as e:
        errors+=1
        print('待重试',name,repr(e))
for name in sorted(set(texts)-set(audio)):
    print('等待音频',name)
if args.test:
    for name in sorted(done):
        r=records[name]
        lang=r['lang'] or 'de'
        if lang not in TEST or not 1<=r['seconds']<=60:
            print('已入库，跳过试听（语言或时长）',name)
            continue
        base=jobs[name][3]
        try:
            text=Path(str(base)+'.txt').read_text('utf8').strip()
            tag=hashlib.sha256(repr((r['key'],text,MODEL,TEST[lang])).encode()).hexdigest()
            previous = Path(r.get('export') or (Path('outputs/auto')/(name+'.wav')))
            if r.get('test') == tag and previous.is_file():
                continue
            folder = Path('output') / date.today().isoformat()
            stem = Path(name).name
            dest = folder / (stem + '.wav')
            version = 1
            while dest.exists() or dest.is_symlink():
                version += 1
                dest = folder / f'{stem}_{version:02d}.wav' 
            dest.parent.mkdir(parents=True,exist_ok=True)
            synth(Path(str(base)+'.wav'),text,TEST[lang],dest)
            r['test']=tag
            r['export']=str(dest)
            save()
            print('可试听',dest,flush=True)
        except Exception as e:
            errors+=1
            print('试听待重试',name,repr(e))
print('本次扫描结束，异常数',errors)
raise SystemExit(int(errors>0))
PY
