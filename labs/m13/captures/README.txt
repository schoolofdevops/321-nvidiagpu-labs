Captured on a real NVIDIA L4 (Google Cloud g2-standard-4, Spot), 2026-12-18, one run.
Server: vllm/vllm-openai (vLLM 0.35.0 per the startup log) with microsoft/Phi-3-mini-4k-instruct, --max-model-len 4096.
Supplied for the Module 13 lab. These are not output from your machine.

File                        What it is
startup.log                 docker logs of the first server, start to "Application startup complete"
start-time.txt, ready-time.txt  UTC time docker run was started, and time /health first answered
images.txt                  docker images on the VM after the pull (SIZE column)
gpu-memory-loaded.csv       nvidia-smi six signals, model loaded, no requests yet
signals-during-load.csv     nvidia-smi sample every 2 s while the load test ran (concurrency 1, 4, 16)
load-results.txt            one line per load-test run
gpu-memory-after-load.csv   nvidia-smi six signals right after the load test
nvidia-smi-loaded.txt       plain nvidia-smi with the model loaded (first server only)
compute-apps.csv            nvidia-smi --query-compute-apps with the model loaded
pull.log                    docker pull output (layer lines shortened on the page)
second-server.log           docker run output of a second vLLM server started on the same GPU; the last line is its exit code

pull.log is the raw pull output without the "done" marker line the capture script added.

Edits from the raw capture: the "$ command" first line and "[exit 0]" last line that the capture script
wrapped around each short file were removed. Nothing else changed. The capture contains no user name, IP
address or GPU UUID.
