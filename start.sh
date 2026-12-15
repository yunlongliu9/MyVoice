#!/bin/bash
set -e
cd "$(dirname "$0")"
if [ "${CONDA_DEFAULT_ENV:-}" != myvoice ] && command -v conda >/dev/null; then
    source "$(conda info --base)/etc/profile.d/conda.sh"
    conda activate myvoice
fi
set -u
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
exec python3 -m myvoice "$@"
