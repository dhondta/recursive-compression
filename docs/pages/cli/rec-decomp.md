# `rec-decomp`: decompress an archive

`rec-decomp` decompresses an archive, then the archives it contains, until
only other files are left. These are put in the current folder.

```console
$ rec-decomp [options] archive
```

## Options

| Option | Description |
|---|---|
| `-d` | Delete the input archive, if everything was decompressed without error. |
| `-p` | Print the content of the resulting files, if printable. |
| `--unsafe` | Also extract shell archives (see the warning below). |
| `-v`, `--verbose` | Show debug information, including each decompressed archive. |

`--help` also lists the timing options.

!!! danger "Shell archives"
    A `shar` archive is a shell script, and extracting it **executes the code it
    contains**. By default, `rec-decomp` leaves such archives as is. Use
    `--unsafe` only if you trust the input archive.

## Output

```console
$ rec-decomp Vdpxp8Qy
12:34:56 [INFO] Rounds : 10
12:34:56 [INFO] Algos  : 7
12:34:56 [INFO] Files  :
- file1 (4f79457b1ce1e1864cbcfa9b207a3cae6a13d44bb72dd163472f9dd83abdf6c9)
- file2 (693a587d4beed392abbc420d1fac17aa9846255c51838131bf65a3cd60ef008f)
12:34:56 [INFO] Data   : a secret
```

Each resulting file comes with its SHA256, and its number of occurrences if it
was found more than once.

- Existing files are never overwritten: a file with the same name but another
  content is saved as `name-1.ext`, `name-2.ext`, ...
- The subfolders stored in the archives are kept.
- Links and special files are skipped.
- Nested archives that cannot be extracted (damaged, password-protected, no
  tool available, ...) are output as is, with a warning.
- If the input is not recognized as an archive, its bytes are reversed for a
  second try.

!!! note
    Files that are themselves archives are decompressed too, even if they were
    the original input of `rec-comp`.

!!! warning "Archive bombs"
    There is no limit on the decompressed size. Do not decompress untrusted
    archives without limiting the disk space, for example in a container.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | At least one archive was decompressed. |
| 1 | The input could not be decompressed, or the tool was interrupted. |
| 2 | Bad input. |
