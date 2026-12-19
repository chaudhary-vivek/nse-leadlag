## Interview Q&A

**Q: A module-level object is built at import time. What's the downside?**  
A: Any file that imports from that module triggers the construction immediately —
even in tests that don't need it. If the construction is slow or fails (e.g. no
network in CI), the test suite breaks at import, not at the call site, which is
confusing to debug. Module-level state is also harder to mock in tests.

**Q: Why did we make _calendar a module level object?**  

A: mcal.get_calendar("NSE") loads a full holiday list and builds internal data structures. If we put it inside trading_days(), that cost would be paid on every single call. download.py will call trading_days() in a loop over ~10 years of dates — that's thousands of calls. Paying the construction cost thousands of times instead of once is wasteful.

**Q: What is __init__.py and where do you put it?**. 

A: It marks a directory as a Python package, making it importable. You put it in every directory containing Python code you want to import — in this project, everything under src/leadlag/ and tests/. Directories that are run directly (scripts/), or contain non-Python files (configs/, data/), don't need one.

It's empty because its presence is what matters, not its contents. You can put code in it (e.g. re-exporting functions to shorten import paths), but for a research project that adds complexity for no benefit — a reader has to check __init__.py to understand what's available, whereas explicit imports like from leadlag.utils.calendar import trading_days are self-documenting.

**Q: How would someone install and run this project from scratch?**
**Q: How do you manage dependencies in your projects?**
**Q: How do you make sure everyone on the team has the same environment?"**. 

A: We use hatchling as the build backend with uv for environment management. pyproject.toml declares lower-bound dependencies; uv resolves the full dependency graph and writes exact versions to uv.lock, which is committed to git. Anyone cloning the repo runs uv sync --extra dev and gets an identical environment. The src/ layout ensures the package must be installed before it can be imported, which prevents accidentally running uninstalled code during tests.

**Q; Why I used hatching/uv and not any of the alternatives**.  

A: Why hatchling over setuptools:
- setuptools requires a setup.py or setup.cfg in addition to pyproject.toml for full configuration. Hatchling is pyproject.toml-only — one file, less boilerplate.
- Hatchling is the default for uv init, so it's the natural choice when using uv.

Why uv over pip/venv/poetry/conda:
- vs pip + venv: uv does both dependency resolution and environment management in one tool, and it's 10–100x faster than pip because it's written in Rust.
- vs poetry: poetry is opinionated and has its own lock format. uv uses the standard pyproject.toml format and is faster.
- vs conda: conda is for scientific environments where you need non-Python packages (C libraries, CUDA). For a pure Python project, it's overkill and slower.

**Q; In utils.calendar.trading_days(), You have a list comprehension [ts.date() for ts in schedule.index if not (ts.month == 1 and ts.day == 1)]. What's the difference between putting the filter in the list comprehension versus filtering the DataFrame before iterating?**. 

A: Both loop through schedule.index exactly once — the list comprehension filter doesn't save iterations.

The real differences:

List comprehension filter (what we did):
[ts.date() for ts in schedule.index if not (ts.month == 1 and ts.day == 1)]
- Operates on individual Python Timestamp objects one at a time
- Pure Python loop — slower per element

DataFrame filter first:
filtered = schedule[~((schedule.index.month == 1) & (schedule.inde
[ts.date() for ts in filtered.index]
- Uses vectorised NumPy operations on the whole index at once
- Faster for large DataFrames — NumPy operates in C, not Python

For our use case (at most a few thousand trading days) the difference is immeasurable. We chose the list comprehension because it's more readable, not because it's
faster.

Rule of thumb: for small data, prefer readability. For large arrayns.