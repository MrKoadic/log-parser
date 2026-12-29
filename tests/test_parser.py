import json
import subprocess
import sys

import pytest

from log_parser.core import analyze, normalize


def test_normalize_volatile_fields():
    assert normalize('2026-01-02T03:04:05Z request 123 failed 10.1.2.3') == '<timestamp> request <number> failed <ip>'
    assert normalize('id=550e8400-e29b-41d4-a716-446655440000') == 'id=<uuid>'


def test_text_grouping_and_limit():
    result = analyze(['INFO ready\n', 'ERROR request 12 failed\n', 'ERROR request 13 failed\n', 'FATAL disk\n'], max_groups=1)
    assert result.lines == 4
    assert result.errors == 3
    assert result.groups[0].count == 2
    assert result.overflow == 1


def test_json_levels_and_invalid_json():
    result = analyze(['{"level":"error","message":"failed 1"}', '{"severity":"CRITICAL","msg":"failed 2"}', '{broken', '{"level":"info","message":"ok"}'], mode='jsonl')
    assert result.errors == 2
    assert result.malformed == 1
    assert result.groups[0].count == 2


def test_length_limit():
    result = analyze(['ERROR ' + 'x' * 40], max_line_length=20)
    assert result.skipped == 1


@pytest.mark.parametrize('kwargs', [{'max_groups': 0}, {'max_line_length': 0}, {'mode': 'wrong'}])
def test_invalid_options(kwargs):
    with pytest.raises(ValueError):
        analyze([], **kwargs)


def test_cli_stdin_json():
    result = subprocess.run([sys.executable, '-m', 'log_parser', '-', '--format', 'json'], input='ERROR code 123\nERROR code 456\n', text=True, capture_output=True)
    assert result.returncode == 0
    assert json.loads(result.stdout)['groups'][0]['count'] == 2


def test_cli_file_and_fail_on_errors(tmp_path):
    path = tmp_path / 'service.log'
    path.write_text('ERROR failed\n')
    result = subprocess.run([sys.executable, '-m', 'log_parser', str(path), '--fail-on-errors'], text=True, capture_output=True)
    assert result.returncode == 1
    assert 'failed' in result.stdout


def test_cli_missing_file():
    result = subprocess.run([sys.executable, '-m', 'log_parser', '/does/not/exist'], text=True, capture_output=True)
    assert result.returncode == 2
    assert 'Traceback' not in result.stderr


def test_json_nonobjects_and_nonstring_messages():
    result = analyze(['[]', 'null', '{"level":"error","message":{}}'], mode='jsonl')
    assert result.malformed == 3


def test_bounded_lines():
    import io

    from log_parser.core import bounded_lines

    assert list(bounded_lines(io.StringIO('ERROR ' + 'x' * 40 + '\nOK\n'), 20)) == [' ' * 21, 'OK\n']
    assert list(bounded_lines(io.StringIO('x' * 21), 20)) == [' ' * 21]


def test_main_in_process(monkeypatch, capsys, tmp_path):
    import io

    from log_parser.cli import main

    monkeypatch.setattr(sys, 'stdin', io.StringIO('ERROR code 1\n'))
    assert main(['-', '--format', 'json']) == 0
    assert json.loads(capsys.readouterr().out)['errors'] == 1
    path = tmp_path / 'x.log'
    path.write_text('ERROR failed\n')
    assert main([str(path), '--fail-on-errors']) == 1
    assert 'failed' in capsys.readouterr().out
    assert main(['/does/not/exist']) == 2
    assert 'log-parser' in capsys.readouterr().err
    assert main(['-', '--max-groups', '0']) == 2


def test_text_output_escapes_control_characters(tmp_path, capsys):
    from log_parser.cli import main

    path = tmp_path / 'x.log'
    path.write_text('ERROR \x1b]0;changed\x07\n')
    assert main([str(path)]) == 0
    assert '\x1b' not in capsys.readouterr().out
