# Runbook: one GPU server

First command for every case:

    nvidia-smi --query-gpu=index,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw,power.limit --format=csv

## Memory in use and no work

- Signal: memory used, utilisation 0% in several samples, idle temperature and power.
- Cause: a program holds the GPU and does no work.
- Action: not a GPU fault. Find the owner of the process and ask whether the GPU is still needed.

## Busy and slow

- Signal: high utilisation, temperature above the maximum operating temperature, thermal slowdown Active, clock far below the maximum.
- Cause: the GPU cannot get rid of its heat.
- Action: check server fans, airflow and room temperature. Move the work away until the cooling is fixed.

## A model that will not load

- Signal: memory used close to the total. Utilisation can be low.
- Cause: GPU memory ran out before GPU time did.
- Action: compare what the model needs with the free memory. Free memory, use a smaller model, or use another GPU.

## A GPU that disappears

- Signal: one GPU reported as lost or missing, nvidia-smi ends with an error, Xid 79 in the kernel log.
- Cause: the GPU stopped answering on the PCIe bus. Usually hardware.
- Action: stop sending work to that GPU. Record the Xid and the time, check hardware logs, contact the hardware vendor.
