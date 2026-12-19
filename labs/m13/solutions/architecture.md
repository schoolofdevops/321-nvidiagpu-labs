# Architecture proposal: the shared GPU platform

One section per team. After each colon, write the choice. In the Evidence line, name the file in
`gpu-platform` that supports the choice, for example `sizing/fit-report.md`.

## assist

- Node pool: A100 pool, one whole GPU per server replica
- Sharing mode: whole GPU, no sharing, because the serving software keeps most GPU memory for itself
- Quota: 2 GPUs
- Serving software: vLLM
- Reason: the fit report shows the assist request at 32 concurrent requests does not fit an L4 but fits an A100, and a model server holds most of the GPU memory it is given, so a second server on the same GPU fails as in the incident.
- Evidence: sizing/fit-report.md, quotas/team-quotas.yaml, serving/capacity.md, runbook/model-server.md

## docs-batch

- Node pool: H100 pool
- Sharing mode: whole GPU
- Quota: 4 GPUs
- Serving software: batch jobs, no always-on server
- Reason: at 4-bit the model fits only the H100 in the fit report, and batch work can run when the GPU is free.
- Evidence: sizing/fit-report.md, quotas/team-quotas.yaml

## research

- Node pool: T4 pool
- Sharing mode: time-slicing
- Quota: 4 GPUs
- Serving software: notebooks, no model server
- Reason: one user per notebook fits every GPU in the fit report, and idle notebooks are the case sharing is for.
- Evidence: sizing/fit-report.md, sharing/choices.md, quotas/cost-report.md
