import argparse
import json
import sys
from contextlib import nullcontext
from dataclasses import asdict

from .core import analyze, bounded_lines


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='Group recurring errors from streaming logs.')
    parser.add_argument('file', help='UTF-8 log file, or - for stdin')
    parser.add_argument('--input', choices=('text', 'jsonl'), default='text')
    parser.add_argument('--format', choices=('text', 'json'), default='text')
    parser.add_argument('--max-groups', type=int, default=1000)
    parser.add_argument('--max-line-length', type=int, default=65536)
    parser.add_argument('--fail-on-errors', action='store_true')
    args = parser.parse_args(argv)
    try:
        if args.max_groups < 1 or args.max_line_length < 1:
            raise ValueError('Limits must be positive integers')
        context = nullcontext(sys.stdin) if args.file == '-' else open(args.file, encoding='utf-8', errors='replace')
        with context as stream:
            report = analyze(bounded_lines(stream, args.max_line_length), mode=args.input,
                             max_groups=args.max_groups, max_line_length=args.max_line_length)
        if args.format == 'json':
            print(json.dumps(asdict(report), indent=2))
        else:
            print(f'Lines: {report.lines} | Errors: {report.errors} | Groups: {len(report.groups)}')
            print(f'Malformed: {report.malformed} | Oversized: {report.skipped} | Ungrouped: {report.overflow}')
            for group in report.groups:
                signature = json.dumps(group.signature, ensure_ascii=True)[1:-1]
                print(f'{group.count:>8}  {signature}')
        return 1 if args.fail_on_errors and report.errors else 0
    except (OSError, ValueError) as error:
        print(f'log-parser: {error}', file=sys.stderr)
        return 2
