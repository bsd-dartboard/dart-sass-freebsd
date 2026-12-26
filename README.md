# dart-sass-freebsd

The FreeBSD port of [Dart Sass](https://sass-lang.com/dart-sass/),
[`textproc/dart-sass`](textproc/dart-sass/), and the automation that keeps it
up to date. The port builds `sass` as a native executable with
[lang/dart](https://github.com/bsd-dartboard/dart-sdk-freebsd).

textproc/dart-sass is in the ports tree
([f86d158d835c](https://cgit.FreeBSD.org/ports/commit/?id=f86d158d835c),
[bug 299287](https://bugs.freebsd.org/bugzilla/show_bug.cgi?id=299287)).
This repository is where updates are prepared and tested before they go to
Bugzilla.

The repository has the ports tree layout, so it can be used as a poudriere
overlay. Its `textproc/dart-sass` matches the tree's apart from updates that
haven't been committed yet: the ports patch replaces the tree's port with
this one, so anything else that differs would end up in the patch. A change
made in the tree (by a committer, or by a tree-wide sweep) is copied back
here.

## How updates work

1. [`check.yml`](.github/workflows/check.yml) runs daily. When pub.dev has a
   stable sass newer than the port, it starts the port update. If an earlier
   port update for that version failed, the check fails instead, every day,
   until the update is rerun by hand.
2. [`port-update.yml`](.github/workflows/port-update.yml):
   - sets `DISTVERSION`, and `SASS_PROTOCOL_VERSION` from the sass/sass
     revision upstream's Homebrew formula pins for the release
     ([`tools/sass-info.py`](tools/sass-info.py));
   - re-resolves the Dart dependencies (`make pub-deps`, with `makesum`) in a
     FreeBSD VM and checks the lockfile hashes against distinfo;
   - runs `poudriere testport -b latest` in 15.1 and 14.5 jails;
   - installs the port, checks the version and the embedded protocol,
     compiles Bootstrap, and runs [sass-spec](https://github.com/sass/sass-spec)
     at the last commit before the release, compared with
     [`known-failures.txt`](.github/spec/known-failures.txt)
     ([`tools/spec-compare.py`](tools/spec-compare.py));
   - makes the ports patch with `git format-patch` against ports main and
     publishes it as a release named after the version;
   - opens a pull request with the results and a draft for Bugzilla.
3. The maintainer reviews the pull request, files the patch on Bugzilla as
   a new "Update to X" bug, and merges it.

The patch is always made against ports main. If the previous update hasn't
been committed yet, the new patch includes it too; the pull request then
says so, and the patch goes to the open update bug (obsoleting the earlier
one) instead of a new bug.

## Updating by hand

```sh
python3 tools/sass-info.py set 2.3.0   # DISTVERSION, SASS_PROTOCOL_VERSION
# On FreeBSD, with lang/dart installed; three separate make runs, because
# one make reads Makefile.pubs only once, before pub-deps rewrites it.
make -C textproc/dart-sass makesum
make -C textproc/dart-sass pub-deps
make -C textproc/dart-sass makesum
python3 tools/sass-info.py verify
```
