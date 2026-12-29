log-parser
==========

Stream large UTF-8 logs and identify recurring errors without loading the complete file into memory.

Features
--------

- Text logs and newline-delimited JSON logs.
- Error grouping with timestamp, UUID, IPv4 and numeric token normalization.
- Bounded group count and line size with explicit overflow counters.
- Human-readable summaries and JSON reports for scripts.
- Standard input support and optional failure exit status for automation.

Install
-------

Python 3.11 or newer is required. From a checkout:

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install .
```

On Windows, activate the environment with `.venv\Scripts\activate`.

Usage
-----

```sh
log-parser examples/service.log
log-parser examples/service.log --format json > report.json
cat examples/service.log | log-parser - --max-groups 500 --fail-on-errors
log-parser application.jsonl --input jsonl --format json
```

Text input includes lines containing the whole words `ERROR`, `FATAL`, `CRITICAL` or `PANIC`, case-insensitively. JSONL input uses a `level` or `severity` field and a string `message` or `msg` field:

```json
{"level": "error", "message": "request 102 timed out"}
```

`request 102 timed out` and `request 103 timed out` share the signature `request <number> timed out`. Groups are ordered by count, then signature. `sample` in JSON reports retains the first original message, so reports may contain confidential log data. Review reports before sharing them.

Limits and behavior
-------------------

The default limits are 1,000 groups and 65,536 characters per line. Configure them with `--max-groups` and `--max-line-length`. Input lines longer than the limit are discarded as a single oversized line. New signatures encountered after the group limit increase `overflow`; existing groups continue to accumulate counts. This preserves first-seen groups rather than guaranteeing the globally most frequent groups.

Grouping uses immutable dictionary updates. Each retained error copies the current group index, so grouping overhead grows with both the error count and the number of retained groups. Raising `--max-groups` substantially can reduce throughput; keep this limit close to the number of groups you actually need.

Memory use is bounded by the group count multiplied by the line length. Input is read incrementally, including oversized lines. The public `analyze` function also accepts an iterable of lines; callers remain responsible for producing that iterable without buffering the complete input. Invalid UTF-8 bytes are replaced by the CLI.

Malformed JSON, non-object JSON, and non-string JSON messages increase `malformed`. JSON records without a recognized error level are ignored. Multiline stack traces are treated as independent lines. Normalization is heuristic and can combine unrelated errors that differ only by a number. This release does not parse structured stack traces, rotate files, follow live logs, or redact secrets.

Exit codes are `0` for a completed scan, `1` when `--fail-on-errors` finds errors, and `2` for usage or I/O errors. Malformed and oversized lines are visible in report counters and do not alone cause failure.

Python API
----------

```python
from log_parser import analyze

with open("application.log", encoding="utf-8") as stream:
    report = analyze(stream, max_groups=500)

for group in report.groups:
    print(group.count, group.signature)
```

Development
-----------

```sh
python -m pip install -e '.[dev]'
python -m pytest
python -m ruff check .
python -m build
```

Tests exercise grouping, malformed input, resource limits and CLI behavior. The test command enforces at least 80% line coverage. Contributions should include a focused regression test and pass the same checks.

Community
---------

See [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), and [SECURITY.md](SECURITY.md). Licensed under the [MIT License](LICENSE).
