# GPU sharing choices

- research (notebooks, bursty, each used by one person): time-slicing on the T4 pool. The notebooks are light and idle most of the time, and the users trust each other.
- assist (online service, must answer quickly at all times): a whole GPU. Nothing else may take its GPU time or its memory.
- docs-batch (batch jobs from several projects on the A100 pool, must not disturb each other): MIG on the A100s, in a real cluster. Each job gets its own memory and a fault in one cannot stop another.
