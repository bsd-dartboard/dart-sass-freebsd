#!/usr/bin/env python3
"""Compare a sass-spec run with the known FreeBSD failures.

    spec-compare.py <sass-spec output> <known-failures.txt> <summary.md>

The known-failures file lists spec paths (one per line, as sass-spec prints
them after "Failure: " or "Error: "), with # comments giving the reason.
Writes a Markdown summary and prints key=value lines (also to
$GITHUB_OUTPUT): new is the number of failures that are not known; it
exits 1 when there are any, or when the run has no result line.
"""
import os
import re
import sys


def main(log_path, known_path, summary_path):
    with open(log_path, errors='replace') as f:
        log = f.read()
    # A reason is a block of consecutive comment lines; a test line after it
    # ends the block, a new comment line after a test line starts a new one.
    known, reason, reasons, in_comment = [], '', {}, False
    with open(known_path) as f:
        for line in f:
            line = line.strip()
            if line.startswith('#'):
                text = line.lstrip('# ')
                reason = f'{reason} {text}' if in_comment else text
                in_comment = True
            elif line:
                known.append(line)
                reasons[line] = reason
                in_comment = False
            else:
                in_comment = False
    failed = sorted(set(re.findall(r'^(?:Failure|Error): (\S+)$', log, re.M)))
    m = re.search(r'^(\d+) runs, (\d+) passing, (\d+) failures, (\d+) todo, '
                  r'(\d+) ignored, (\d+) errors$', log, re.M)
    new = [t for t in failed if t not in known]
    fixed = [t for t in known if t not in failed]
    lines = ['## sass-spec', '']
    if m:
        runs, passing, failures, todo, ignored, errors = m.groups()
        lines.append(f'**{passing} of {runs} pass**: {failures} failures, {errors} errors, '
                     f'{todo} todo, {ignored} ignored.')
    else:
        lines.append('**No result line: sass-spec did not finish.**')
    lines += ['', f'- Known FreeBSD failures: {len(failed) - len(new)} '
                  f'(listed in `.github/spec/known-failures.txt`)',
              f'- New failures: {len(new)}',
              f'- Known failures that now pass: {len(fixed)}']
    by_reason = {}
    for t in failed:
        if t in known:
            by_reason.setdefault(reasons[t], []).append(t)
    for r, tests in by_reason.items():
        lines += ['', f'<details><summary>Known: {r} ({len(tests)})</summary>', '', '```']
        lines += tests + ['```', '', '</details>']
    if new:
        lines += ['', '### New failures', '', '```'] + new + ['```']
    if fixed:
        lines += ['', '### Known failures that now pass', '', '```'] + fixed + ['```']
    with open(summary_path, 'w', newline='') as f:
        f.write('\n'.join(lines) + '\n')
    values = {'new': len(new), 'known': len(failed) - len(new), 'fixed': len(fixed),
              'finished': 'true' if m else 'false'}
    out = '\n'.join(f'{k}={v}' for k, v in values.items())
    print(out)
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as f:
            f.write(out + '\n')
    return 1 if new or not m else 0


if __name__ == '__main__':
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    sys.exit(main(*sys.argv[1:]))
