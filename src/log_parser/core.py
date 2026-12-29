import json
import re
from collections.abc import Iterable
from dataclasses import dataclass

_TIMESTAMP = re.compile(r'\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?\b')
_UUID = re.compile(r'\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b', re.I)
_IP = re.compile(r'\b(?:\d{1,3}\.){3}\d{1,3}\b')
_NUMBER = re.compile(r'\b(?:0x[0-9a-f]+|\d+(?:\.\d+)?)\b', re.I)
_ERROR = re.compile(r'\b(?:ERROR|FATAL|CRITICAL|PANIC)\b', re.I)


@dataclass(frozen=True)
class Group:
    signature: str
    count: int
    sample: str


@dataclass(frozen=True)
class Report:
    lines: int
    errors: int
    malformed: int
    skipped: int
    overflow: int
    groups: tuple[Group, ...]


def normalize(message: str) -> str:
    value = _TIMESTAMP.sub('<timestamp>', message)
    value = _UUID.sub('<uuid>', value)
    value = _IP.sub('<ip>', value)
    value = _NUMBER.sub('<number>', value)
    return ' '.join(value.split())


def analyze(lines: Iterable[str], *, mode: str = 'text', max_groups: int = 1000,
            max_line_length: int = 65536) -> Report:
    if max_groups < 1 or max_line_length < 1 or mode not in {'text', 'jsonl'}:
        raise ValueError('Invalid parser limits or input mode')
    groups: dict[str, Group] = {}
    count = errors = malformed = skipped = overflow = 0
    for line in lines:
        count += 1
        if len(line) > max_line_length:
            skipped += 1
            continue
        message = line.strip()
        if mode == 'jsonl':
            try:
                item = json.loads(message)
            except (ValueError, RecursionError):
                malformed += 1
                continue
            if not isinstance(item, dict):
                malformed += 1
                continue
            message = item.get('message', item.get('msg', ''))
            if not isinstance(message, str):
                malformed += 1
                continue
            if str(item.get('level', item.get('severity', ''))).upper() not in {'ERROR', 'FATAL', 'CRITICAL', 'PANIC'}:
                continue
        elif not _ERROR.search(message):
            continue
        errors += 1
        signature = normalize(message)
        if signature in groups:
            previous = groups[signature]
            groups = {**groups, signature: Group(signature, previous.count + 1, previous.sample)}
        elif len(groups) < max_groups:
            groups = {**groups, signature: Group(signature, 1, message)}
        else:
            overflow += 1
    ordered = tuple(sorted(groups.values(), key=lambda group: (-group.count, group.signature)))
    return Report(count, errors, malformed, skipped, overflow, ordered)


def bounded_lines(stream, limit: int):
    while True:
        chunk = stream.readline(limit + 1)
        if not chunk:
            return
        if len(chunk) > limit and not chunk.endswith('\n'):
            while chunk and not chunk.endswith('\n'):
                chunk = stream.readline(limit + 1)
            yield ' ' * (limit + 1)
        else:
            yield chunk
