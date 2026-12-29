# Python API

```python
from reccomp import Compressor, Decompressor

c = Compressor(["file1", "file2"], rounds=5, data="secret")
print(c.archive)

d = Decompressor(c.archive)
print(d.files)  # {'file1': ('<sha256>', 1), 'file2': ('<sha256>', 1)}
print(d.data)   # b'secret'
```

Both classes do the whole work when instantiated, and put the results in the
current folder. While they run, they change the current folder of the process,
so do not run several instances in threads at the same time.

## `Compressor`

| Argument | Default | Description |
|---|---|---|
| `files` | | List of paths. The filenames must be distinct. |
| `charset` | letters and digits | Characters of the random archive name. |
| `n` | 8 | Length of the random archive name. |
| `rounds` | 10 | Number of compression rounds. |
| `formats` | `None` | List or comma-separated string of formats (`None`: all the available ones). |
| `reverse` | `False` | Reverse the bytes of the resulting archive. |
| `data` | `None` | Data to be hidden, as a string or bytes. |
| `chunks` | 10 | Maximum number of chunks the data is split in. |
| `delete` | `False` | Delete the input files once all the rounds are done. |
| `fix` | `False` | Check each archive and use another format if it is damaged. |
| `pbar` | `None` | Function that returns an iterator from the number of rounds. |

| Attribute | Description |
|---|---|
| `archive` | Path to the resulting archive (`None` if interrupted before the end of the first round). |
| `rounds` | Number of rounds done. |

## `Decompressor`

| Argument | Default | Description |
|---|---|---|
| `archive` | | Path to the archive. |
| `display` | `False` | Log the content of the resulting files, if printable. |
| `delete` | `False` | Delete the archive if everything was decompressed without error. |
| `unsafe` | `False` | Also extract shell archives, **which executes the code they contain**. |

| Attribute | Description |
|---|---|
| `files` | Dictionary of the resulting files: relative path as the key, tuple with the SHA256 and the number of occurrences as the value. |
| `data` | Hidden data, as bytes. |
| `rounds` | Number of archives decompressed (0 if the input could not be decompressed). |

## Common arguments and attributes

| Name | Description |
|---|---|
| `logger` | Argument: logger to be used (default: a silent one). |
| `silent` | Argument: do not report the results. |
| `temp_dir` | Argument: parent of the temporary folder (default: the one of the system). |
| `interrupted` | Attribute: whether Ctrl+C was pressed. |

## Exceptions

- `InvalidInput` (a `ValueError`): bad input file or parameter. Nothing was
  changed.
- `PatoolError`: no usable format is left for compressing the files.
