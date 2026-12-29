# How it works

## Recognizing archives

The nested archives have random names without extension, so the format comes
from the description given by `file`. It is compared with a table of patterns,
`SIGNATURES` in `src/reccomp/base.py`, anchored to the start of the
description.

The format is then passed to Patool explicitly. Otherwise, Patool would for
example extract a gzipped tar at once, while it holds two layers.

## Compression

At each round, `Compressor`:

1. picks a random format, avoiding the previous one if possible. If there are
   several files, only formats that support this are considered. This also
   applies to the first round with a single file, to keep its name;
2. creates the archive. If this fails, the format is discarded and another one
   is picked;
3. with `--no-error`, extracts the archive and compares the hashes;
4. replaces the files with the archive, under a random name.

## Hidden data

The bytes of the data are reversed, then split in chunks. Each chunk is
hex-encoded and becomes the name of an empty file, archived along with the
previous archive. The last chunk is embedded first, so that decompression finds
the chunks in the right order.

`Decompressor` considers any empty file with a lowercase hexadecimal name as a
chunk. Other empty files are output normally.

## Decompression

`Decompressor` handles a queue of archives, starting with the input. Each one is
extracted to its own temporary folder, then:

- the archives found are added to the queue;
- the other files are moved to the current folder.

An archive with the same hash as one of its parents is not extracted again, so
that archives that contain themselves do not cause an endless loop.

When an extraction fails but gives some files, for example because of trailing
bytes in a gzip file, these are used and a warning is displayed.

## Temporary files

Everything happens in a private folder (`reccomp-*`) of the system's temporary
folder, removed at the end, even after an error or an interrupt.
