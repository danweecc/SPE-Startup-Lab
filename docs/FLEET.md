# Matched Startup Lab tests

Run these commands from the simulator checkout with its Python environment. Use the firmware subdirectory of a private library, keeping the service image outside it. The tools use simulated processor pairs and fresh virtual EEPROM. The dashboard test binds only to loopback, launches a temporary server configuration and substitutes a LAB-only port list. No physical hardware is needed.

## Select a scheduler

With the machine otherwise idle, run the following once after building the native helper. In the examples, replace FW with your absolute firmware directory and quote paths containing spaces.

~~~text
python fast_blocks.py
python simulator/host_scheduler.py FW/2K-FA/13_08_20_A.pk1
~~~

The calibration runs three rotating rounds of the 4.2-second control sequence with the reference scheduler, sequential C execution and parallel C execution. All snapshots have to agree with each other and the reference digest. The panel selects dual execution if it beats the faster reference or serial median by at least 3 percent in throughput and wins at least two rounds. It otherwise uses the faster of reference and serial. This is a short proxy for interactive performance, not a measurement of every workload.

The panel reads .native/scheduler.json on launch. The choice is local to the checkout. Changing the computer, Python, Unicorn, helper binary or key simulator source files invalidates the cached selection. Missing or stale data uses the reference scheduler. Re-run calibration after these changes. The SPE_SCHEDULER environment variable accepts auto (default), reference, serial or dual. Explicit non-native SPE_FAST settings keep the reference path. Worker processes used for batch tests use their own specified mode. Manual single stepping on a paused panel uses the reference path.

## Independent workers

~~~text
python simulator/worker_scaling.py FW/2K-FA/13_08_20_A.pk1 --counts 1 2 4 6 8 --rounds 3
~~~

Choose counts appropriate for available memory and host load. Each process runs a separate pair sequentially. A barrier starts each wave. The time includes rig construction and state checks and excludes process startup. Aggregate throughput equals 4.2 seconds times the process count divided by the median wave duration. The smallest tested count within 5 percent of peak is a useful candidate when reserving capacity. A maximum at the highest count tested does not establish a global optimum.

## Repeatable ATU and dashboard workloads

~~~text
python experiments/atu_timing.py "FW/1.5K-FA Taurus/08_06_26_A_T.pk4"
python experiments/dashboard_matrix.py FW/2K-FA/13_08_20_A.pk1 /path/to/spe-server
python experiments/dashboard_matrix.py FW/2K-FA/13_08_20_A.pk1 /path/to/spe-server --cat
~~~

Add `--sensitivity` to the ATU command for detector-only, network-only, quiet and four additional nominal seeds. The ATU benchmark uses the TR0003 14.050 MHz sample, 10 W virtual input and source-side first placement. Wall time includes setup, startup, selection, tracing and tuning. The stop timestamp is measured within the tuning scenario. Nominal enables both the deterministic detector (seed 701) and the RF network. Verify the command path as well as the ending score. Neither case establishes hardware calibration.

The [dashboard environment](DASHBOARD-TIMING.md) needs Playwright, Chromium, an available lab port 17332 and a local LAB2 server. The CAT option injects simulated Icom frequency broadcasts on CPU2 input 1 and checks CPU1 frequency at each 1.5-second boundary. Each of six connected windows alternates 7.100 and 14.250 MHz twice. Both modes require ONLINE, UART and SPI activity with no page errors.

## Distributed regression

Use the same source revision, reference CSV and private firmware on all hosts. No service or shared network drive is required. Assign each machine a distinct zero-based index. For example, run on host 0 and repeat on hosts 1, 2 and 3 with the index and output filename changed.

~~~text
python simulator/fleet_regression.py part0.json --library FW --index 0 --count 4
~~~

Each host takes IDs whose remainder on division by count equals its index. For every assigned package it compares all three schedulers, then checks the saved state digest. Transfer only the result files to one machine. Use unused output names.

~~~text
python simulator/fleet_regression.py combined.json --merge part0.json part1.json part2.json part3.json
~~~

The merge verifies assignments and coverage, digest, elapsed simulated time, SPI count, number of EEPROM stores and checkpoint count. It rejects duplicate, missing or inconsistent results. This checks emulator equivalence for these inputs. It cannot establish physical equivalence or firmware installation safety.
