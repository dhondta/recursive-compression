# -*- coding: UTF-8 -*-
"""Recursive decompression.

"""
import os
import re
import shutil
import stat
import tempfile
from collections import deque
from string import printable

from .base import *
from .base import UNSAFE_FORMATS


__all__ = ["Decompressor"]


class Decompressor(Base):
    """
    This decompresses an archive, then the archives it contains, and so on until there are only other files left. These
     are put in the current folder, never overwriting an existing file.

    :param archive: path to the archive
    :param display: display the content of the resulting files, if printable
    :param delete:  delete the input archive once decompressed without error
    :param unsafe:  also extract shell archives, WHICH EXECUTES THE CODE THEY CONTAIN
    :param kwargs:  logger, temp_dir, silent (see Base)

    Attributes set once done:
    - files:  dictionary of resulting files, with their path relative to the current folder as the key and a tuple with
               their SHA256 and their number of occurrences as the value
    - data:   hidden data found in the nested archives (bytes)
    - rounds: number of archives that were decompressed
    """
    def __init__(self, archive, display=False, delete=False, unsafe=False, **kwargs):
        super().__init__(**kwargs)
        self.data, self.files, self.rounds = b"", {}, 0
        self._chunks, self._display, self._errors, self._unsafe = "", display, 0, unsafe
        source = os.path.abspath(archive)
        if not os.path.isfile(source):
            raise InvalidInput(f"'{archive}' does not exist or is not a file")
        with self._session() as self._temp_dir:
            name = os.path.basename(source)
            path, (descr, fmt) = source, archive_format(source)
            if fmt is None:
                self.logger.debug("Reversing bytes...")
                path = os.path.join(self._temp_dir, "reversed")
                reverse_file(source, path)
                descr, fmt = archive_format(path)
            # queue of (path, name, description, format, hashes of the parent archives)
            self._queue = deque()
            if fmt is not None:
                self._queue.append((path, name, descr, fmt, frozenset()))
            while len(self._queue) > 0:
                path, name, descr, fmt, parents = self._queue.popleft()
                if self.interrupted:
                    if path != source:
                        self._output(path, name)
                    continue
                self._decompress(path, name, descr, fmt, parents, path == source)
        if self._chunks:
            self.data = bytes.fromhex(self._chunks)[::-1]
        if self.rounds == 0:
            if not self.interrupted:
                self.logger.error("Decompression failed")
                self.logger.warning("If you are sure this is an archive, it may be obfuscated with an unknown encoding "
                                    "or a tool may be missing for its format")
            return
        if delete and self._errors == 0 and not self.interrupted:
            os.remove(source)
        if not self._silent:
            self._report()

    def _decompress(self, path, name, descr, fmt, parents, is_source):
        """ Decompress an archive, queueing the archives it contains and outputting the other files. """
        self.logger.debug(f"Decompressing '{name}' ({descr})...")
        digest, error = hash_file(path), None
        if fmt in UNSAFE_FORMATS and not self._unsafe:
            error = f"extracting {fmt} archives executes the code they contain, this has to be allowed explicitly"
        elif digest in parents:
            error = "this archive contains itself"
        outdir = tempfile.mkdtemp(prefix="out-", dir=self._temp_dir)
        # give the archive a neutral name, so that a file that takes its name from the archive can be told apart
        neutral = tempfile.mkdtemp(prefix="in-", dir=self._temp_dir)
        link = os.path.join(neutral, f"{os.path.basename(neutral)}.{fmt}")
        if is_source:
            try:
                os.link(path, link)
            except OSError:  # e.g. other filesystem
                shutil.copyfile(path, link)
        else:
            shutil.move(path, link)
        if error is None:
            try:
                decompress(link, outdir, fmt)
            except PatoolError as e:
                error = str(e)
        files = self._walk(outdir)
        # when the extraction fails, go on with what could be extracted (e.g. gzip with trailing garbage), if any
        if error is not None:
            if self.interrupted or not any(os.path.getsize(f) > 0 for f, _ in files):
                files = []
            if not self.interrupted:
                self._errors += 1
                self.logger.warning(f"Error with {fmt} archive '{name}': {error}")
        elif len(files) == 0:
            self.logger.warning(f"No file found in {fmt} archive '{name}'")
        if len(files) == 0:
            # do not lose a nested archive that could not be extracted
            if len(parents) > 0:
                self._output(link, name)
            if len(parents) > 0 or error is not None:
                return
        self.rounds += 1
        self._used_formats.append(fmt)
        for f, relpath in files:
            if relpath == os.path.basename(neutral):
                relpath = name
            self._process(f, relpath, parents | {digest})
        shutil.rmtree(neutral, ignore_errors=True)

    def _walk(self, folder):
        """ List the regular files of a folder with their relative path, not following links from untrusted archives. """
        files = []
        for root, dirs, filenames in os.walk(folder):
            os.chmod(root, 0o700)
            for d in dirs:
                # ensure that the subfolders can be walked, and removed afterwards
                if not os.path.islink(os.path.join(root, d)):
                    os.chmod(os.path.join(root, d), 0o700)
            for f in filenames + [d for d in dirs if os.path.islink(os.path.join(root, d))]:
                path = os.path.join(root, f)
                if not stat.S_ISREG(os.lstat(path).st_mode):
                    self.logger.warning(f"Skipped link or special file: {f}")
                    continue
                os.chmod(path, 0o600 | (os.lstat(path).st_mode & 0o777))
                files.append((path, os.path.relpath(path, folder)))
        return sorted(files, key=lambda x: x[1])

    def _process(self, path, name, parents):
        """ Handle an extracted file: hidden data, nested archive or resulting file. """
        self.logger.debug(f"=> {name}")
        if os.path.getsize(path) == 0 and re.match(r"([0-9a-f]{2})+$", name):
            self._chunks += name
            return
        descr, fmt = archive_format(path)
        if fmt is not None:
            self._queue.append((path, name, descr, fmt, parents))
        else:
            self._output(path, name)

    def _output(self, path, name):
        """ Move a file to the current folder, unless the same file is already there. """
        digest, cwd = hash_file(path), os.path.realpath(self.cwd)
        folder = os.path.dirname(name)
        # refuse to write through an existing link or file that stands in the way of a subfolder
        if folder:
            parent = os.path.join(cwd, folder)
            try:
                # check for links first, as makedirs would create subfolders through them
                if os.path.realpath(parent) != parent:
                    raise NotADirectoryError(parent)
                os.makedirs(parent, exist_ok=True)
            except OSError:
                name = os.path.basename(name)
        (root, ext), i, relpath = os.path.splitext(name), 0, name
        while os.path.lexists(os.path.join(cwd, relpath)):
            existing = os.path.join(cwd, relpath)
            if os.path.isfile(existing) and not os.path.islink(existing) and hash_file(existing) == digest:
                self.files[relpath] = (digest, self.files.get(relpath, (digest, 0))[1] + 1)
                return
            i += 1
            relpath = f"{root}-{i}{ext}"
        if self._display:
            self._show(path)
        shutil.move(path, os.path.join(cwd, relpath))
        self.files[relpath] = (digest, 1)

    def _show(self, path):
        """ Display the content of a file, if printable. """
        with open(path, 'rb') as f:
            content = f.read().strip()
        try:
            text = content.decode()
            if len(text) > 0 and sum(c in printable for c in text) / len(text) < .9:
                raise ValueError
        except ValueError:
            text = "<<< Non-printable content >>>"
        getattr(self.logger, "success", self.logger.info)(text)

    def _report(self):
        """ Report the results. """
        self.logger.info(f"Rounds : {self.rounds}")
        self._report_formats()
        self.logger.info(f"File{[' ', 's'][len(self.files) > 1]}  :")
        for f, (digest, count) in sorted(self.files.items()):
            print(f"- {f} ({digest}){['', f' x{count}'][count > 1]}")
        if self.data:
            data = self.data.decode(errors="backslashreplace")
            getattr(self.logger, "success", self.logger.info)(f"Data   : {data}")
