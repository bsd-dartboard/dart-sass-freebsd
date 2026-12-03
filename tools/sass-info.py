#!/usr/bin/env python3
"""Release information for textproc/dart-sass, and port edits.

    sass-info.py next             the newest stable sass on pub.dev, if it is
                                  newer than the port's DISTVERSION
    sass-info.py info <version>   what an update to <version> needs
    sass-info.py set <version>    update the Makefile to <version>
    sass-info.py verify           files/pubspec.lock against distinfo

Run from the repository root. Output is key=value lines (also appended to
$GITHUB_OUTPUT when set). GH_TOKEN, if set, is used for the GitHub API.

info:
- published, sdk_min: from pub.dev.
- language_rev: the sass/sass revision that upstream's Homebrew formula
  (sass/homebrew-sass, Formula/sass.rb) pins for <version>, found in the
  formula's git history.
- protocol: spec/EMBEDDED_PROTOCOL_VERSION at language_rev, which is what
  the port's SASS_PROTOCOL_VERSION must be.
- spec_rev: the last sass/sass-spec commit before <version> was published,
  for running sass-spec.
"""
import json
import os
import re
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = os.path.join(ROOT, 'textproc', 'dart-sass')


def http_get(url, api=False):
    headers = {'User-Agent': 'dart-sass-freebsd'}
    token = os.environ.get('GH_TOKEN')
    if api and token:
        headers['Authorization'] = f'Bearer {token}'
    if api:
        headers['Accept'] = 'application/vnd.github+json'
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode()


def gh(path):
    return json.loads(http_get('https://api.github.com/' + path, api=True))


def emit(values):
    lines = [f'{k}={v}' for k, v in values.items()]
    print('\n'.join(lines))
    out = os.environ.get('GITHUB_OUTPUT')
    if out:
        with open(out, 'a') as f:
            f.write('\n'.join(lines) + '\n')


def vkey(v):
    return tuple(int(x) for x in v.split('.'))


def makefile():
    with open(os.path.join(PORT, 'Makefile'), newline='') as f:
        return f.read()


def var(mk, name):
    m = re.search(rf'^{name}=\t+(\S+)$', mk, re.M)
    return m.group(1) if m else None


def pub():
    return json.loads(http_get('https://pub.dev/api/packages/sass'))


def stable(versions):
    return [v for v in versions if re.fullmatch(r'\d+\.\d+\.\d+', v['version'])]


def cmd_next():
    current = var(makefile(), 'DISTVERSION')
    latest = max(stable(pub()['versions']), key=lambda v: vkey(v['version']))['version']
    emit({'current': current, 'latest': latest,
          'target': latest if vkey(latest) > vkey(current) else ''})


def language_rev(version):
    """The sass/sass revision the Homebrew formula pins for <version>."""
    want = f'/archive/{version}.tar.gz'
    page = 1
    while page <= 10:
        commits = gh(f'repos/sass/homebrew-sass/commits?path=Formula/sass.rb&per_page=100&page={page}')
        if not commits:
            break
        for c in commits:
            text = http_get('https://raw.githubusercontent.com/sass/homebrew-sass/'
                            f'{c["sha"]}/Formula/sass.rb')
            if want in text:
                m = re.search(r'resource "language" do.*?revision: "([0-9a-f]{40})"', text, re.S)
                if not m:
                    raise SystemExit(f'Formula/sass.rb at {c["sha"]}: no language revision')
                return m.group(1)
        page += 1
    raise SystemExit(f'no Homebrew formula for sass {version} yet')


def info(version):
    data = pub()
    rel = next((v for v in data['versions'] if v['version'] == version), None)
    if rel is None:
        raise SystemExit(f'sass {version} is not on pub.dev')
    published = rel['published']
    sdk = rel['pubspec'].get('environment', {}).get('sdk', '')
    m = re.search(r'>=\s*([0-9][0-9.]*)', sdk)
    lang = language_rev(version)
    protocol = http_get('https://raw.githubusercontent.com/sass/sass/'
                        f'{lang}/spec/EMBEDDED_PROTOCOL_VERSION').strip()
    until = urllib.parse.quote(published)
    spec = gh(f'repos/sass/sass-spec/commits?sha=main&until={until}&per_page=1')[0]['sha']
    return {'version': version, 'published': published, 'sdk_min': m.group(1) if m else '',
            'language_rev': lang, 'protocol': protocol, 'spec_rev': spec}


def cmd_info(version):
    emit(info(version))


def cmd_set(version):
    i = info(version)
    path = os.path.join(PORT, 'Makefile')
    mk = makefile()
    old_version, old_protocol = var(mk, 'DISTVERSION'), var(mk, 'SASS_PROTOCOL_VERSION')
    for name, value in (('DISTVERSION', version), ('SASS_PROTOCOL_VERSION', i['protocol'])):
        mk, n = re.subn(rf'^({name}=\t+)\S+$', lambda m: m.group(1) + value, mk, count=1, flags=re.M)
        if n != 1:
            raise SystemExit(f'Makefile: no {name}')
    mk = re.sub(r'^PORTREVISION=\t+\S+\n', '', mk, flags=re.M)
    with open(path, 'w', newline='') as f:
        f.write(mk)
    emit(dict(i, old_version=old_version, old_protocol=old_protocol))


def cmd_verify():
    """Every package in files/pubspec.lock has the lockfile's sha256 in
    distinfo, and distinfo has nothing else from dart-pub but the sass
    archive itself."""
    with open(os.path.join(PORT, 'files', 'pubspec.lock')) as f:
        lock = f.read()
    with open(os.path.join(PORT, 'distinfo')) as f:
        dist = dict(re.findall(r'^SHA256 \(dart-pub/(\S+)\.tar\.gz\) = (\S+)$', f.read(), re.M))
    version = var(makefile(), 'DISTVERSION')
    dist.pop(f'sass-{version}', None)
    want = {}
    for m in re.finditer(r'^  (\S+):\n(?:    .*\n)*', lock, re.M):
        block = m.group(0)
        v = re.search(r'^    version: "?([^"\n]+?)"?$', block, re.M)
        h = re.search(r'^      sha256: "?([0-9a-f]{64})"?$', block, re.M)
        if v and h:
            want[f'{m.group(1)}-{v.group(1)}'] = h.group(1)
    bad = sorted(set(want) ^ set(dist)) + sorted(k for k in want if k in dist and want[k] != dist[k])
    for k in bad:
        print(f'mismatch: {k} lock={want.get(k)} distinfo={dist.get(k)}', file=sys.stderr)
    emit({'pubs': len(want), 'mismatches': len(bad)})
    if bad:
        sys.exit(1)


if __name__ == '__main__':
    a = sys.argv[1:]
    if a == ['next']:
        cmd_next()
    elif len(a) == 2 and a[0] == 'info':
        cmd_info(a[1])
    elif len(a) == 2 and a[0] == 'set':
        cmd_set(a[1])
    elif a == ['verify']:
        cmd_verify()
    else:
        raise SystemExit(__doc__)
