# Offline checks

Run from the repository root after installing the [dependencies](../README.md#quick-start).

~~~sh
python verify.py
python module_lab.py
python tests/run_offline.py -v
~~~

The runner selects the unittest classes. Several other files here are older standalone trials that read command-line arguments at import time. Use the [experiment environment](../experiments/README.md) for them. Some checks require the optional compiled helper or a particular host feature and will report a skip when unavailable.

Use `python fast_blocks.py` to rebuild the native helper after moving to this layout. Its cache lives under simulator/.native. Tests of the paired C programs have their own [setup](../c-lab/UNIFIED.md).
