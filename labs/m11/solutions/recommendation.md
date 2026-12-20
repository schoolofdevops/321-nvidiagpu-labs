# GPU recommendation

From the sample week in quotas/cost-report.md.

| Team | What the report shows | Recommendation |
|---|---|---|
| research | Used 8%, the highest idle share | Share: keep the notebooks on time-sliced T4s and lower the quota after one more week of readings |
| assist | Used 55%, the lowest cost per useful GPU hour | Keep: the service is busy and needs its GPUs ready, so no change |
| docs-batch | Used 30%, the largest idle cost | Right-size: hold A100s only while jobs run, and use the cheaper price for jobs that can restart |
