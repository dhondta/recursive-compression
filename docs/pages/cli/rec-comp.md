# `rec-comp`: compress files

`rec-comp` compresses files to nested archives, with a randomly chosen
algorithm at each round. The resulting archive is put in the current folder.

```console
$ rec-comp [options] files [files ...]
```

## Options

| Option | Default | Description |
|---|---|---|
| `-c CHARSET` | letters and digits | Characters of the random archive name. A name never starts with `-` or `.`. |
| `-d` | off | Delete the input files, once all the rounds are done. |
| `-f FORMATS` | `all` | Comma-separated list of formats (see [below](#formats)). |
| `-n NCHARS` | 8 | Length of the random archive name. |
| `-r ROUNDS`, `--rounds ROUNDS` | 10 | Number of compression rounds. |
| `--no-error` | off | Extract each archive after its creation, and use another format if the content differs. This is slower. |
| `--reverse` | off | Reverse the bytes of the resulting archive. |
| `--data DATA` | | Data to be hidden in the nested archives. |
| `--chunks CHUNKS` | 10 | Maximum number of chunks the data is split in. |
| `-p`, `--progress` | off | Show a progress bar. |
| `-v`, `--verbose` | off | Show debug information, including the format of each round. |

`--help` also lists the timing options.

## Formats

By default, `rec-comp` uses each format that can be both created and extracted
with the tools installed on the system. `-f` takes their names, or the aliases
`bz2`, `bz3`, `gz`, `lha`, `lz`, `lzo`, `z` and `zst`.

The formats `arc`, `shar` and `zoo` are used only when they are listed with
`-f`. The first and the last truncate long filenames, and `rec-decomp` extracts
`shar` archives only with `--unsafe`.

!!! note "Formats for a single file"
    `bzip2`, `bzip3`, `compress`, `gzip`, `lrzip`, `lz4`, `lzip`, `lzma`,
    `lzop`, `rzip`, `xz` and `zstd` compress exactly one file and may lose its
    name. If you only select some of these, several input files cannot be
    compressed, data cannot be embedded, and a warning tells that the name of
    the input file is not kept.

## Hidden data

```console
$ rec-comp file1 file2 -r 10 --data "a secret"
12:34:56 [INFO] Rounds : 10
12:34:56 [INFO] Algos  : 7
12:34:56 [INFO] Archive: Vdpxp8Qy
```

The data is stored as the names of empty files, added to the nested archives
from the second round on. It requires at least 2 rounds, and up to 120 bytes
fit in each chunk. This is steganography, not encryption: anyone who
decompresses the archive can read the data.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | All the rounds were done. |
| 1 | Interrupted. With Ctrl+C, the archive holds the rounds done so far and the input files are kept. |
| 2 | Bad input, or no usable format. |
