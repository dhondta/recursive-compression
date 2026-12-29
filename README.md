<p align="center" id="top"><img src="https://github.com/dhondta/recursive-compression/raw/main/docs/pages/img/logo.png"></p>
<h1 align="center">Recursive Compression</h1>
<h3 align="center">Recursively (de)compress nested archives.</h3>

[![PyPi](https://img.shields.io/pypi/v/recursive-compression.svg)](https://pypi.python.org/pypi/recursive-compression/)
[![Python Versions](https://img.shields.io/pypi/pyversions/recursive-compression.svg)](https://pypi.python.org/pypi/recursive-compression/)
[![Read The Docs](https://readthedocs.org/projects/recursive-compression/badge/?version=latest)](https://recursive-compression.readthedocs.io/en/latest/?badge=latest)
[![Build Status](https://github.com/dhondta/recursive-compression/actions/workflows/python-package.yml/badge.svg)](https://github.com/dhondta/recursive-compression/actions/workflows/python-package.yml)
[![Security](https://github.com/dhondta/recursive-compression/actions/workflows/security.yml/badge.svg)](https://github.com/dhondta/recursive-compression/actions/workflows/security.yml)
[![Coverage Status](https://raw.githubusercontent.com/dhondta/recursive-compression/coverage-badge/docs/coverage.svg)](#)
[![License](https://img.shields.io/pypi/l/recursive-compression.svg)](https://pypi.python.org/pypi/recursive-compression/)

This package provides two tools, `rec-comp` and `rec-decomp`, that recursively compress files to nested archives and decompress them, using the many formats supported by [Patool](https://github.com/wummel/patool). It is built with [Tinyscript](https://github.com/dhondta/python-tinyscript).

## :floppy_disk: Installation

```console
$ pip install recursive-compression
```

It requires Python 3.10 or later, on Linux, and the `file` command. The usable formats depend on the archiving tools installed on the system, for example:

```console
$ sudo apt install arj cpio file lrzip lz4 lzip lzop ncompress p7zip-full rzip zstd
```

## :sunglasses: Usage

Compress files with 10 rounds of randomly chosen algorithms, hiding some data in the nested archives:

```console
$ rec-comp file1 file2 -r 10 --data "a secret"
12:34:56 [INFO] Rounds : 10
12:34:56 [INFO] Algos  : 7
12:34:56 [INFO] Archive: Vdpxp8Qy
```

Decompress the archive down to the original files:

```console
$ rec-decomp Vdpxp8Qy
12:34:56 [INFO] Rounds : 10
12:34:56 [INFO] Algos  : 7
12:34:56 [INFO] Files  :
- file1 (4f79457b1ce1e1864cbcfa9b207a3cae6a13d44bb72dd163472f9dd83abdf6c9)
- file2 (693a587d4beed392abbc420d1fac17aa9846255c51838131bf65a3cd60ef008f)
12:34:56 [INFO] Data   : a secret
```

Other examples:

```console
$ rec-comp file -f 7z,tar,xz --no-error   # select the formats and check each archive
$ rec-comp file -c abcd -n 10 --reverse   # tune the archive name and reverse its bytes
$ rec-decomp archive.zip -p               # display the resulting files, if printable
```

> [!WARNING]
> Extracting a shell archive executes the code it contains. `rec-decomp` leaves these as is, unless `--unsafe` is used.

From Python:

```python
from reccomp import Compressor, Decompressor

c = Compressor(["file1", "file2"], rounds=5)
d = Decompressor(c.archive)
print(d.rounds, d.files)
```

## :books: Documentation

- [Installation](https://github.com/dhondta/recursive-compression/blob/main/docs/pages/installation.md)
- Command-line tools: [`rec-comp`](https://github.com/dhondta/recursive-compression/blob/main/docs/pages/cli/rec-comp.md), [`rec-decomp`](https://github.com/dhondta/recursive-compression/blob/main/docs/pages/cli/rec-decomp.md)
- [Python API](https://github.com/dhondta/recursive-compression/blob/main/docs/pages/api.md)
- [How it works](https://github.com/dhondta/recursive-compression/blob/main/docs/pages/internals.md)
- [Contributing](https://github.com/dhondta/recursive-compression/blob/main/docs/pages/contributing.md)

<p align="center"><a href="#top"><img src="https://img.shields.io/badge/Back%20to%20top--lightgrey?style=social" alt="Back to top" height="20"/></a></p>
