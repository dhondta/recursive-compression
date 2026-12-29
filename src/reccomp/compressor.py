# -*- coding: UTF-8 -*-
"""Recursive compression.

"""
import os
import shutil
import tempfile
from math import ceil
from random import choice
from string import ascii_letters, digits

from .base import *
from .base import SHORT_NAME_FORMATS


__all__ = ["Compressor"]


MAX_CHUNK = 120  # bytes ; a chunk is stored as a hexadecimal filename, limited to 255 characters


class Compressor(Base):
    """
    This compresses files to nested archives, using a randomly chosen algorithm at each round. The resulting archive is
     put in the current folder.

    :param files:   list of files to be archived
    :param charset: characters used for generating random archive names
    :param n:       length of random archive names
    :param rounds:  number of compression rounds
    :param formats: formats to be used, as a list or a comma-separated string (default: all the available ones)
    :param reverse: reverse the bytes of the resulting archive
    :param data:    hidden data to be embedded in the nested archives
    :param chunks:  number of chunks the data is to be split in
    :param delete:  delete the input files once compressed
    :param fix:     check each archive after its creation and use another algorithm if it is damaged
    :param pbar:    function returning an iterator from a number of rounds, for displaying the progress
    :param kwargs:  logger, temp_dir, silent (see Base)

    Attributes set once done:
    - archive: path to the resulting archive (None if nothing was compressed)
    - rounds:  number of rounds that were run
    """
    def __init__(self, files=(), charset=ascii_letters + digits, n=8, rounds=10, formats=None, reverse=False, data=None,
                 chunks=10, delete=False, fix=False, pbar=None, **kwargs):
        super().__init__(**kwargs)
        self.archive, self.rounds, self._fix = None, 0, fix
        # check the inputs before touching anything
        sources = [os.path.abspath(f) for f in files]
        if len(sources) == 0:
            raise InvalidInput("No file to be archived")
        for f in sources:
            if not os.path.isfile(f):
                raise InvalidInput(f"'{f}' does not exist or is not a file")
        names = [os.path.basename(f) for f in sources]
        if len(set(names)) < len(names):
            raise InvalidInput("Input files should have distinct names")
        if rounds < 1 or n < 1 or chunks < 1:
            raise InvalidInput("The numbers of rounds, characters and chunks should be positive")
        # a leading '-' could be taken for an option by the archiving tools ; a leading '.' gives a hidden file
        self._charset, self._first, self._n = charset, [c for c in charset if c not in "-."], n
        if len(self._first) == 0 or "/" in charset or "\0" in charset:
            raise InvalidInput("Bad character set for the archive names")
        self._formats = available_formats(formats)
        self._last = None
        embed = self._split(data, chunks, rounds)
        with self._session() as temp_dir:
            work = os.path.join(temp_dir, "work")
            os.mkdir(work)
            for f, name in zip(sources, names):
                shutil.copy(f, os.path.join(work, name))
            # Patool stores the paths as given, hence working from the folder of the files
            os.chdir(work)
            self._files = names
            for i in (pbar(rounds) if pbar else None) or range(rounds):
                if i in embed:
                    open(embed[i], 'wb').close()
                    self._files.append(embed[i])
                if self.interrupted or not self._compress(temp_dir):
                    break
                self.rounds += 1
            if self.rounds == 0:
                return
            if self.rounds < rounds:
                self.logger.warning(f"Interrupted after {self.rounds} rounds")
            result = self._files[0]
            if reverse:
                result = os.path.join(temp_dir, "reversed")
                reverse_file(self._files[0], result)
            self.archive = ensure_new(os.path.join(self.cwd, self._files[0]))
            shutil.move(result, self.archive)
        if delete and self.rounds == rounds:
            for f in sources:
                os.remove(f)
        if not self._silent:
            self.logger.info(f"Rounds : {self.rounds}")
            self._report_formats()
            self.logger.info(f"Archive: {os.path.basename(self.archive)}")

    def _split(self, data, chunks, rounds):
        """ Map rounds to the names of the empty files that hold the data.

        The data is reversed as a whole, then its chunks are embedded from the last one, so that the first archive to be
         decompressed gives the first chunk.
        """
        if not data:
            return {}
        if isinstance(data, str):
            data = data.encode()
        # no data in the first round, as it would be mixed with the input files
        chunks = min(chunks, len(data), rounds - 1)
        if chunks == 0:
            raise InvalidInput("Embedding data requires at least 2 rounds")
        size = ceil(len(data) / chunks)
        if size > MAX_CHUNK:
            raise InvalidInput(f"Data too long ; at most {MAX_CHUNK} bytes can be embedded per chunk, with at most "
                               "one chunk per round after the first one")
        if all(f in SINGLE_FILE_FORMATS | SHORT_NAME_FORMATS for f in self._formats):
            raise InvalidInput("Embedding data requires a format that supports multiple files")
        data = data[::-1]
        parts = [data[i:i+size].hex() for i in range(0, len(data), size)][::-1]
        step = (rounds - 1) // len(parts)
        return {1 + i * step: part for i, part in enumerate(parts)}

    def _candidates(self):
        """ List the formats that can be used for the current files. """
        containers = [f for f in self._formats if f not in SINGLE_FILE_FORMATS | SHORT_NAME_FORMATS]
        if len(self._files) > 1:
            return containers
        # the first round should keep the name of the input file, whenever possible
        if self.rounds == 0:
            if len(containers) > 0:
                return containers
            self.logger.warning("The selected formats do not keep the name of the input file")
        return self._formats

    def _compress(self, temp_dir):
        """ Run a compression round, trying randomly chosen formats until one succeeds.

        :return: whether the current files were compressed (False if interrupted)
        """
        while not self.interrupted:
            candidates = self._candidates()
            if len(candidates) == 0:
                raise PatoolError("No valid compression algorithm available")
            # avoid using the same format twice in a row
            fmt = choice([f for f in candidates if f != self._last] or candidates)
            self.logger.debug(f"Compressing '{', '.join(self._files)}' ({fmt})...")
            # some tools append their extension when it is missing
            archive = os.path.join(temp_dir, f"archive.{fmt}")
            try:
                compress(archive, [f"./{f}" if f.startswith("-") else f for f in self._files], fmt)
                if self._fix:
                    self._check(archive, fmt, temp_dir)
            except PatoolError as e:
                if os.path.exists(archive):
                    os.remove(archive)
                if not self.interrupted:
                    self.logger.debug(f"[!] {fmt} discarded ({e})")
                    self._formats.remove(fmt)
                continue
            for f in self._files:
                os.remove(f)
            name = choice(self._first) + "".join(choice(self._charset) for _ in range(self._n - 1))
            shutil.move(archive, name)
            self.logger.debug(f"=> {name}")
            self._files, self._last = [name], fmt
            self._used_formats.append(fmt)
            return True
        return False

    def _check(self, archive, fmt, temp_dir):
        """ Check that an archive is recognized and gives back the current files. """
        found = archive_format(archive)[1]
        if found != fmt:
            raise PatoolError(f"archive recognized as {found}")
        outdir = tempfile.mkdtemp(prefix="check-", dir=temp_dir)
        try:
            decompress(archive, outdir, fmt)
            before = {f: hash_file(f) for f in self._files}
            after = {f: hash_file(os.path.join(outdir, f)) for f in os.listdir(outdir)
                     if os.path.isfile(os.path.join(outdir, f))}
            if fmt in SINGLE_FILE_FORMATS:
                before, after = list(before.values()), list(after.values())
            if before != after:
                raise PatoolError("integrity check failed")
        finally:
            shutil.rmtree(outdir, ignore_errors=True)
