# Runs on the GPU server. Starts one container with one GPU and prints what the container sees.
set -euo pipefail
IMAGE="docker.io/nvidia/cuda:12.4.1-base-ubuntu22.04"
ctr -n k8s.io run --rm --device nvidia.com/gpu=0 "$IMAGE" gpu-check \
  nvidia-smi --query-gpu=index,name,utilization.gpu,memory.used,memory.total --format=csv
