#!/usr/bin/env bash
# One Spot VM with one NVIDIA L4 GPU on Google Cloud, from an image that ships NVIDIA driver 580.
#   bash server/create-gpu-vm.sh --dry-run   print the command, create nothing
#   bash server/create-gpu-vm.sh --create    create the VM (this costs money)
set -euo pipefail

NAME="gpu-server-1"
ZONE="us-central1-a"
MACHINE_TYPE="g2-standard-4"
IMAGE_FAMILY="common-cu129-ubuntu-2204-nvidia-580"
IMAGE_PROJECT="deeplearning-platform-release"
BOOT_DISK_SIZE="100GB"

flags=(
  "--zone=$ZONE"
  "--machine-type=$MACHINE_TYPE"
  "--image-family=$IMAGE_FAMILY"
  "--image-project=$IMAGE_PROJECT"
  "--boot-disk-size=$BOOT_DISK_SIZE"
  "--maintenance-policy=TERMINATE"
  "--provisioning-model=SPOT"
  "--instance-termination-action=DELETE"
)

case "${1:-}" in
  --dry-run)
    echo "Dry run: nothing is created. The command would be:"
    echo "  gcloud compute instances create $NAME \\"
    last=$((${#flags[@]} - 1))
    for i in "${!flags[@]}"; do
      if [ "$i" -lt "$last" ]; then echo "    ${flags[$i]} \\"; else echo "    ${flags[$i]}"; fi
    done
    echo "To delete the VM afterwards:"
    echo "  gcloud compute instances delete $NAME --zone=$ZONE"
    ;;
  --create)
    echo "This creates a VM that is billed for every hour it exists."
    read -r -p "Type yes to continue: " answer
    if [ "$answer" != "yes" ]; then echo "Nothing created."; exit 1; fi
    gcloud compute instances create "$NAME" "${flags[@]}"
    ;;
  *)
    echo "usage: bash server/create-gpu-vm.sh --dry-run | --create" >&2
    exit 2
    ;;
esac
