# testdata

Real output of `nvidia-smi` on the simulated servers (nvml-mock 0.9.0), captured 2026-12-18:
`h100-query.txt`, `h100-topo.txt`, `l40s-query.txt`, `l40s-topo.txt`.

Files named `derived-*` are edited copies of those captures. They stand for cases the simulator does not
produce (a `GPU NUMA ID` of `N/A`, NVLink between some GPUs only, GPUs split unevenly over NUMA nodes).
They are test inputs, not captures.
