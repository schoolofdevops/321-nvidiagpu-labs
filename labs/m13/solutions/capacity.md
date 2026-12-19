# Capacity statement: assist LLM service

- Service: Phi-3-mini-4k-instruct served by vLLM, context limit 4096 tokens
- GPU: one NVIDIA L4, 23034 MiB reported by nvidia-smi
- Memory in use: 21276 MiB with the model loaded and no requests; 21278 MiB after the load test
- Concurrency tested: 1, 4 and 16 clients, 32 requests each run, about 128 output tokens per request
- Throughput at the highest concurrency: 3.65 requests per second and 455 output tokens per second at 16 clients
- Median latency at the highest concurrency: 4.36 s per request, against 3.90 s with one client
- Statement: On one L4 this service answered 16 concurrent short requests at 4.36 s median latency, and throughput kept rising with concurrency up to the 16 tested.
- Limits of this evidence: one run on one L4 with one small model and short prompts; 16 is not the saturation point and was the highest value tested.
