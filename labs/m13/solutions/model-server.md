# Runbook: a second model server fails to start on a GPU that already serves a model

- Signal: the new server exits during model load with "CUDA out of memory" and 2 MiB free on GPU 0; nvidia-smi shows 21276 MiB of 23034 MiB in use by the first server's process while utilisation is 0%.
- Cause: the first server holds almost all of the GPU's memory even when it is idle, so the second server has no memory left for its weights. It is a memory limit, not a compute limit.
- Action: do not retry on the same GPU. Read memory.used and the process list with nvidia-smi, find the owner of the process, and start the second server on a GPU with enough free memory.
- Prevention: give each model server its own GPU through the scheduler (a GPU request in the Pod spec) and the team's quota, and check free memory before starting anything by hand on a shared GPU.
