# Installation

## Requirements

- Linux.
- Python **3.10 or later**. CI runs on 3.10 to 3.13.
- The `file` command, used for recognizing the archives.
- [`patool`](https://pypi.org/project/patool/) and
  [`tinyscript`](https://pypi.org/project/tinyscript/), which pip installs
  automatically.

## From PyPI

```console
$ pip install recursive-compression
```

This installs the `reccomp` Python package and two console scripts:
`rec-comp` and `rec-decomp`.

## From source

```console
$ git clone https://github.com/dhondta/recursive-compression
$ cd recursive-compression
$ pip install .
```

## Archiving tools

Patool runs the archiving tools of the system. Only bzip2, gzip, lzma, tar, xz
and zip can do without them, thanks to Python's standard library. For more
formats, install for example:

```console
$ sudo apt install arj cpio file lrzip lz4 lzip lzop ncompress p7zip-full rzip zstd
```

`patool formats` lists the tools found for each format.
