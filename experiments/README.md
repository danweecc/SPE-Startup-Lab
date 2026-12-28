# Running research scripts

Use the root of SPE-Startup-Lab as your working directory. The desktop launchers configure their own imports. Batch studies use modules from the simulator directory. Set the path in the current terminal before running them.

**PowerShell**

~~~powershell
$env:PYTHONPATH = "$PWD/simulator;$PWD/tests;$PWD/c-lab/.tools"
~~~

**macOS or Linux**

~~~sh
export PYTHONPATH="$PWD/simulator:$PWD/tests:$PWD/c-lab/.tools"
~~~

Try the following offline checks with no firmware.

~~~sh
python experiments/verify_board.py
python experiments/verify_rf.py
python experiments/verify_matrix.py
~~~

For a full example, see [SPI scheduling and arbitration](../hardware/SPI-ARBITRATION.md#reproduce-offline). Build the native helper and the [replacement guests](../c-lab/UNIFIED.md) where required. Keep package libraries outside this checkout. Use new destination names. Some historical generators replace tracked evidence or require the separate Menu Lab project. Check the script before invoking it.

## Finding a moved file

Launchers remain at the root. Reusable analysis modules and simulator internals are in [simulator](../simulator/), standalone runs are here, and tests are in [tests](../tests/). Root-level CSV, JSON and JSONL files moved to [evidence](../evidence/). The model-specific hardware datasets remain beside their reports. The [research library](../docs/README.md) links each investigation to its supporting material.
