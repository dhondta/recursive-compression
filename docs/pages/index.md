# Recursive Compression

<p align="center"><img src="img/logo.png" alt="Recursive Compression logo" width="152"></p>

**Recursive Compression** compresses files to nested archives, choosing a
random algorithm at each round, and decompresses nested archives down to the
files they hold. It relies on [Patool](https://github.com/wummel/patool) for
handling the archive formats.

[![PyPi](https://img.shields.io/pypi/v/recursive-compression.svg)](https://pypi.python.org/pypi/recursive-compression/)
[![Python Versions](https://img.shields.io/pypi/pyversions/recursive-compression.svg)](https://pypi.python.org/pypi/recursive-compression/)
[![Build Status](https://github.com/dhondta/recursive-compression/actions/workflows/python-package.yml/badge.svg)](https://github.com/dhondta/recursive-compression/actions/workflows/python-package.yml)
[![Security](https://github.com/dhondta/recursive-compression/actions/workflows/security.yml/badge.svg)](https://github.com/dhondta/recursive-compression/actions/workflows/security.yml)
[![License](https://img.shields.io/pypi/l/recursive-compression.svg)](https://pypi.python.org/pypi/recursive-compression/)

## Features

- **Two command-line tools**: [`rec-comp`](cli/rec-comp.md) and
  [`rec-decomp`](cli/rec-decomp.md).
- **Many formats**: 7z, bzip2, gzip, rar, tar, xz, zip, zstd, ... depending on
  the [tools installed](installation.md#archiving-tools).
- **Hidden data** embedded in the nested archives.
- **Obfuscation**: random archive names and reversed bytes, which `rec-decomp`
  detects by itself.
- **A small [Python API](api.md)**.

## Quick start

```console
$ rec-comp file1 file2 -r 10 --data "a secret"
12:34:56 [INFO] Rounds : 10
12:34:56 [INFO] Algos  : 7
12:34:56 [INFO] Archive: Vdpxp8Qy
```

```console
$ rec-decomp Vdpxp8Qy
12:34:56 [INFO] Rounds : 10
12:34:56 [INFO] Algos  : 7
12:34:56 [INFO] Files  :
- file1 (4f79457b1ce1e1864cbcfa9b207a3cae6a13d44bb72dd163472f9dd83abdf6c9)
- file2 (693a587d4beed392abbc420d1fac17aa9846255c51838131bf65a3cd60ef008f)
12:34:56 [INFO] Data   : a secret
```
