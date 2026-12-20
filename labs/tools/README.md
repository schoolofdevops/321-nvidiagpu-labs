# labs/tools

Helper files shared by more than one lab.

- `check`: runs the checks of one lab and says which passed. From `labs/gpu-platform`, run `../tools/check m2`
  (add `--optional` for a lab's optional sections). It needs `bash` and `jq`, and it only reads.
- `test-check.sh`: the tests of `check`.

Other helper scripts live in the folder of the lab that uses them (`labs/m2/gpu-fit`, `labs/m10/promql` and so on).
