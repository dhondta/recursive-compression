# Contributing

## Reporting issues

Open an issue on [GitHub](https://github.com/dhondta/recursive-compression/issues)
and include:

- the version (`rec-comp --help` prints it) and the Python version;
- the output of `patool formats`;
- the exact command and its output, ideally with `-v`.

## Security

Please do **not** report vulnerabilities in public issues. See the
[security policy](https://github.com/dhondta/recursive-compression/blob/main/SECURITY.md):
report them privately through the repository's *Security* tab
(*Report a vulnerability*).

Dependencies are monitored by Dependabot and audited with
[pip-audit](https://github.com/pypa/pip-audit) by the `security` workflow
(`.github/workflows/security.yml`), on every push and pull request to `main`
and weekly.

## Development setup

```console
$ sudo apt install arj cpio file lrzip lz4 lzip lzop ncompress p7zip-full rzip zstd
$ git clone https://github.com/dhondta/recursive-compression
$ cd recursive-compression
$ pip install -e .
$ pip install pytest pytest-cov
$ pytest --cov=reccomp
```

The tests cover each format whose tools are installed. CI
(`.github/workflows/python-package.yml`) runs them on Python 3.10 to 3.13.

## Adding a format

The format must be supported by Patool. Add the start of its `file` description
to `SIGNATURES` in `src/reccomp/base.py`, and its name to `SINGLE_FILE_FORMATS`
if it compresses exactly one file. The tests then include it automatically.

## Releasing

The version is stored in `src/reccomp/VERSION.txt`. On every push to `main`,
CI checks whether that version is already on PyPI. If not, it builds the
package and publishes it.

## Building this documentation

```console
$ pip install -r docs/requirements.txt
$ mkdocs serve -f docs/mkdocs.yml          # live preview at http://127.0.0.1:8000
$ mkdocs build --strict -f docs/mkdocs.yml # what Read the Docs runs
```

Read the Docs builds the site from `.readthedocs.yaml` at the root of the
repository.
