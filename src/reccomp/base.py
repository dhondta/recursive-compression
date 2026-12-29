# -*- coding: UTF-8 -*-
"""Archive formats, Patool wrappers and base class of the (de)compressors.

"""
import hashlib
import inspect
import logging
import os
import re
import shutil
import signal
import subprocess
import tempfile
import threading
from contextlib import contextmanager

import patoolib
from patoolib.util import PatoolError


__all__ = ["archive_format", "available_formats", "compress", "decompress", "ensure_new", "hash_file", "reverse_file",
           "Base", "InvalidInput", "PatoolError", "SINGLE_FILE_FORMATS"]


BLOCK_SIZE = 1 << 20
# descriptions given by file(1) for the supported formats ; these are anchored to the start of the description so that a
#  file that merely mentions a format is not mistaken for an archive (e.g. "POSIX shell script" is not a shell archive)
SIGNATURES = {
    '7z':       r"7-zip archive data",
    'ace':      r"ACE archive data",
    'alzip':    r"ALZ archive data",
    'ar':       r"current ar archive",
    'arc':      r"ARC archive data",
    'arj':      r"ARJ archive data",
    'bzip2':    r"bzip2 compressed data",
    'bzip3':    r"bzip3 compressed data",
    'cab':      r"Microsoft Cabinet archive data",
    'compress': r"compress'd data",
    'cpio':     r"(ASCII )?cpio archive",
    'freearc':  r"FreeArc archive",
    'gzip':     r"gzip compressed data",
    'lrzip':    r"LRZIP compressed data",
    'lz4':      r"LZ4 compressed data",
    'lzh':      r"LHa ",
    'lzip':     r"lzip compressed data",
    'lzma':     r"LZMA compressed data",
    'lzop':     r"lzop compressed data",
    'rar':      r"RAR archive data",
    'rpm':      r"RPM ",
    'rzip':     r"rzip compressed data",
    'shar':     r"shell archive",
    'tar':      r"(POSIX |GNU )?tar archive",
    'wim':      r"Windows imaging \(WIM\) image",
    'xz':       r"XZ compressed data",
    'zip':      r"Zip archive data",
    'zoo':      r"Zoo archive data",
    'zpaq':     r"ZPAQ (file|stream)",
    'zstd':     r"Zstandard compressed data",
}
ALIASES = {'bz2': "bzip2", 'bz3': "bzip3", 'gz': "gzip", 'lha': "lzh", 'lz': "lzip", 'lzo': "lzop", 'z': "compress",
           'zst': "zstd"}
# formats that compress exactly one file and do not reliably store its name
SINGLE_FILE_FORMATS = {"bzip2", "bzip3", "compress", "gzip", "lrzip", "lz4", "lzip", "lzma", "lzop", "rzip", "xz",
                       "zstd"}
# formats that truncate long filenames ; their tools are also unreliable, so these are only used on demand
SHORT_NAME_FORMATS = {"arc", "zoo"}
# formats whose extraction executes code from the archive (unshar pipes it to a shell)
UNSAFE_FORMATS = {"shar"}


class InvalidInput(ValueError):
    """ Raised when the input files or parameters cannot be used. """


def _patool(name, archive, *args, **kwargs):
    """ Run a Patool command, silently and without interaction, on an archive whose format is already known.

    The format is forced so that Patool processes a single layer at a time (it handles e.g. .tar.gz at once otherwise).
    """
    kwargs.update(verbosity=-2, interactive=False)
    func = getattr(patoolib, name)
    if 'format' not in inspect.signature(func).parameters:  # Patool < 5
        func = getattr(patoolib, "_" + name)
    try:
        return func(archive, *args, **kwargs)
    except (OSError, subprocess.SubprocessError) as e:
        raise PatoolError(str(e)) from e


def compress(archive, files, fmt):
    """ Create an archive with the given format. """
    _patool("create_archive", archive, files, format=fmt)
    if not os.path.isfile(archive):
        raise PatoolError(f"no {fmt} archive created")


def decompress(archive, outdir, fmt):
    """ Extract an archive with the given format to a folder. """
    _patool("extract_archive", archive, outdir=outdir, format=fmt)


def archive_format(path):
    """ Determine the format of a file.

    :param path: path to the file
    :return:     description from file(1), format (None if this is not a supported archive)
    """
    descr = subprocess.run(["file", "--brief", "--", path], stdout=subprocess.PIPE, check=True, encoding="utf-8",
                           errors="replace").stdout.strip()
    for fmt, pattern in SIGNATURES.items():
        if re.match(pattern, descr):
            return descr, fmt
    return descr, None


def available_formats(formats=None):
    """ List the formats that can be both created and extracted with the tools installed on the system.

    :param formats: formats to be considered, as a list or a comma-separated string (None, "*" or "all" for every safe and
                     reliable format)
    """
    if formats in [None, "*", "all"]:
        selected, explicit = [f for f in SIGNATURES if f not in UNSAFE_FORMATS | SHORT_NAME_FORMATS], False
    else:
        if isinstance(formats, str):
            formats = formats.split(",")
        selected, explicit = [], True
        for f in formats:
            f = f.strip().lower()
            f = ALIASES.get(f, f)
            if f not in SIGNATURES:
                raise InvalidInput(f"Unknown format '{f}' (should be one of: {', '.join(sorted(SIGNATURES))})")
            if f not in selected:
                selected.append(f)
    available = []
    for f in selected:
        try:
            for command in ["create", "extract"]:
                patoolib.find_archive_program(f, command)
            available.append(f)
        except (KeyError, PatoolError) as e:
            if explicit:
                raise InvalidInput(f"Format '{f}' cannot be used: {e}") from e
    return available


def ensure_new(path):
    """ Derive a path that does not exist yet by appending a counter to the filename.

    :param path: source path
    :return:     path, guaranteed not to exist
    """
    root, ext = os.path.splitext(path)
    i, new = 0, path
    while os.path.lexists(new):
        i += 1
        new = f"{root}-{i}{ext}"
    return new


def hash_file(path):
    """ Compute the SHA256 of a file. """
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(BLOCK_SIZE), b""):
            h.update(block)
    return h.hexdigest()


def reverse_file(source, destination):
    """ Write the bytes of a file in the reverse order to another file, block by block. """
    with open(source, 'rb') as src, open(destination, 'wb') as dst:
        position = src.seek(0, os.SEEK_END)
        while position > 0:
            size = min(BLOCK_SIZE, position)
            position -= size
            src.seek(position)
            dst.write(src.read(size)[::-1])


class Base:
    """ Base class holding the logger, the temporary folder and the interrupt handler.

    :param logger:   logger to be used (default: a silent one)
    :param temp_dir: parent folder of the temporary folder (default: the one of the system)
    :param silent:   do not report the results
    """
    def __init__(self, logger=None, temp_dir=None, silent=False):
        if logger is None:
            logger = logging.getLogger("reccomp")
            logger.addHandler(logging.NullHandler())
        self.cwd = os.getcwd()
        self.interrupted = False
        self.logger = logger
        self._silent = silent
        self._temp_parent = temp_dir
        self._used_formats = []

    def _report_formats(self):
        used = sorted(set(self._used_formats))
        self.logger.info(f"Algos  : {len(used)}")
        self.logger.debug(f"[i] Used algorithms: {','.join(used)}")

    @contextmanager
    def _session(self):
        """ Work in a new private temporary folder, stopping cleanly at the first interrupt.

        A second interrupt triggers the original handler.
        """
        # signal handlers can only be set from the main thread
        main, previous = threading.current_thread() is threading.main_thread(), None
        if main:
            previous = signal.getsignal(signal.SIGINT)

            def _handler(*args):
                self.interrupted = True
                signal.signal(signal.SIGINT, previous or signal.default_int_handler)
            signal.signal(signal.SIGINT, _handler)
        if self._temp_parent is not None:
            os.makedirs(self._temp_parent, exist_ok=True)
        temp_dir = os.path.realpath(tempfile.mkdtemp(prefix="reccomp-", dir=self._temp_parent))
        try:
            yield temp_dir
        finally:
            os.chdir(self.cwd)
            shutil.rmtree(temp_dir, ignore_errors=True)
            if main:
                signal.signal(signal.SIGINT, previous or signal.default_int_handler)
