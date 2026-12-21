#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
if ! command -v conda >/dev/null 2>&1; then
  echo "conda must be installed and available on PATH" >&2
  exit 1
fi

if command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi -L >/dev/null 2>&1; then
  env_file=environment-gpu.yml
  env_name=mdflow-gpu
  echo "Detected an NVIDIA GPU; selecting the CUDA-enabled GROMACS build."
else
  env_file=environment-cpu.yml
  env_name=mdflow-cpu
  echo "No usable NVIDIA GPU detected; selecting the CPU-only GROMACS build."
fi

cd "$repo_root"
if conda env list | awk 'NF && $1 !~ /^#/ { print $1 }' | grep -Fxq "$env_name"; then
  conda env update --name "$env_name" --file "$env_file" --prune
else
  conda env create --file "$env_file"
fi
conda run --name "$env_name" python -m pip install -e '.[test]'
echo "Environment ready. Activate with: conda activate $env_name"
