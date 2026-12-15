#!/bin/bash
set -e
cd "$(dirname "$0")"
if [ "${CONDA_DEFAULT_ENV:-}" != myvoice ] || [ -z "${CONDA_PREFIX:-}" ]; then
    if ! command -v conda >/dev/null; then
        echo '请先运行 conda activate myvoice' >&2
        exit 1
    fi
    source "$(conda info --base)/etc/profile.d/conda.sh"
    conda activate myvoice
fi
set -u
python_bin="${CONDA_PREFIX:?请激活 myvoice}/bin/python"
if [ ! -x "$python_bin" ]; then
    echo "未找到 $python_bin" >&2
    exit 1
fi
if [ "${1:-}" = --install-lingua ]; then
    "$python_bin" -m pip install 'lingua-language-detector>=2,<3'
    exec "$python_bin" -c 'from lingua import LanguageDetectorBuilder; import sys; print("Lingua OK", sys.executable)'
fi
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
exec "$python_bin" -m myvoice "$@"
