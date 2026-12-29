# -*- coding: UTF-8 -*-
import hashlib
import gzip
import io
import logging
import os
import signal
import subprocess
import sys
import tarfile
import threading
import zipfile

import pytest

from reccomp import Compressor, Decompressor, InvalidInput, PatoolError
from reccomp import base, compressor
from reccomp.base import SINGLE_FILE_FORMATS, archive_format, available_formats, reverse_file


SHAR = b"#!/bin/sh\n# This is a shell archive (produced by GNU sharutils 4.15.2).\ntouch pwned\nexit 0\n"


def sha256(content):
    return hashlib.sha256(content).hexdigest()


def make_zip(path, **files):
    with zipfile.ZipFile(path, 'w') as z:
        for name, content in files.items():
            z.writestr(name.replace("__", "/"), content)


@pytest.fixture
def inputs(tmp_path, monkeypatch):
    """ Two input files in a folder, with the current folder being another, empty one. """
    src, out = tmp_path / "in", tmp_path / "out"
    src.mkdir()
    out.mkdir()
    (src / "file1.txt").write_bytes(b"hello\n" * 50)
    (src / "file2.bin").write_bytes(bytes(range(256)) * 20)
    monkeypatch.chdir(out)
    return [str(src / "file1.txt"), str(src / "file2.bin")]


@pytest.fixture(autouse=True)
def no_leftover(tmp_path, monkeypatch):
    """ Check that the temporary folder is always cleaned up. """
    temp = tmp_path / "temp"
    temp.mkdir()
    monkeypatch.setattr(base.tempfile, "tempdir", str(temp))
    handler = signal.getsignal(signal.SIGINT)
    yield
    assert os.listdir(temp) == []
    assert signal.getsignal(signal.SIGINT) is handler


def check(files, paths):
    assert {n: h for n, (h, _) in files.items()} == \
           {os.path.basename(p): sha256(open(p, 'rb').read()) for p in paths}


@pytest.mark.parametrize("fmt", available_formats())
def test_every_format(inputs, fmt):
    paths = inputs[:1] if fmt in SINGLE_FILE_FORMATS else inputs
    c = Compressor(paths, formats=[fmt], rounds=2, fix=True)
    assert c.rounds == 2 and archive_format(c.archive)[1] == fmt
    d = Decompressor(c.archive)
    assert d.rounds == 2
    assert [h for h, _ in d.files.values()] == [sha256(open(p, 'rb').read()) for p in paths]


@pytest.mark.parametrize("n", range(5))
def test_random_formats(inputs, n):
    c = Compressor(inputs, rounds=12)
    assert os.listdir(".") == [os.path.basename(c.archive)]
    d = Decompressor(c.archive)
    assert d.rounds == 12
    check(d.files, inputs)


def test_single_file_keeps_its_name(inputs):
    c = Compressor(inputs[:1], rounds=5)
    check(Decompressor(c.archive).files, inputs[:1])


def test_name_options(inputs):
    c = Compressor(inputs, charset="ab", n=20, rounds=1)
    name = os.path.basename(c.archive)
    assert len(name) == 20 and set(name) <= set("ab")
    # the only possible name is already used
    a1, a2 = Compressor(inputs, charset="a", n=1, rounds=1), Compressor(inputs, charset="a", n=1, rounds=1)
    assert [os.path.basename(a.archive) for a in [a1, a2]] == ["a", "a-1"]


def test_source_is_never_overwritten(inputs, monkeypatch):
    monkeypatch.chdir(os.path.dirname(inputs[0]))
    before = open("file1.txt", 'rb').read()
    c = Compressor(["file1.txt"], rounds=1)
    assert open("file1.txt", 'rb').read() == before
    assert os.path.basename(c.archive) != "file1.txt"


def test_delete(inputs):
    c = Compressor(inputs, rounds=2, delete=True)
    assert not any(os.path.exists(p) for p in inputs)
    d = Decompressor(c.archive, delete=True)
    assert not os.path.exists(c.archive)
    assert len(d.files) == 2


def test_reverse(inputs, monkeypatch):
    monkeypatch.setattr(base, "BLOCK_SIZE", 7)
    c = Compressor(inputs, rounds=3, reverse=True, formats="zip")
    assert os.path.getsize(c.archive) > 0 and archive_format(c.archive)[1] is None
    d = Decompressor(c.archive)
    assert d.rounds == 3
    check(d.files, inputs)
    reverse_file(inputs[0], "reversed")
    assert open("reversed", 'rb').read() == open(inputs[0], 'rb').read()[::-1]


@pytest.mark.parametrize("rounds", [2, 3, 7, 10])
@pytest.mark.parametrize("chunks", [1, 3, 5, 10])
@pytest.mark.parametrize("data", ["x", "this is a secret", "h\u00e9 h\u00e9"])
def test_data(inputs, rounds, chunks, data):
    c = Compressor(inputs, rounds=rounds, chunks=chunks, data=data, formats="tar,zip")
    d = Decompressor(c.archive)
    assert d.data.decode() == data
    check(d.files, inputs)


@pytest.mark.parametrize("kwargs", [
    {'files': []},
    {'files': ["does-not-exist"]},
    {'files': ["."]},
    {'charset': ""},
    {'charset': "a/"},
    {'charset': "-."},
    {'n': 0},
    {'rounds': 0},
    {'formats': "bad"},
    {'formats': "ace"},  # can only be extracted
    {'rounds': 1, 'data': "x"},
    {'rounds': 2, 'data': "x" * 500},
    {'formats': "gz", 'data': "x"},
])
def test_invalid_input(inputs, kwargs):
    with pytest.raises(InvalidInput):
        Compressor(**{'files': inputs, **kwargs})
    assert os.listdir(".") == []


def test_same_names(inputs, tmp_path):
    (tmp_path / "file1.txt").write_text("other")
    with pytest.raises(InvalidInput):
        Compressor(inputs + [str(tmp_path / "file1.txt")])


def test_no_format_for_multiple_files(inputs):
    with pytest.raises(PatoolError):
        Compressor(inputs, formats="gz")
    assert os.listdir(".") == [] and all(os.path.exists(p) for p in inputs)


def test_formats():
    assert available_formats("bz2, GZ,gzip") == ["bzip2", "gzip"]
    # "ar" should not be selected because it is a part of "tar"
    assert available_formats("tar") == ["tar"]
    assert not {"arc", "shar", "zoo"} & set(available_formats())


def test_damaged_archives_are_discarded(inputs, monkeypatch):
    def _compress(archive, files, fmt):
        base.compress(archive, files, fmt)
        if fmt == "zip":
            with open(inputs[0], 'rb') as f, zipfile.ZipFile(archive, 'w') as z:
                z.writestr("file1.txt", f.read()[1:])
    monkeypatch.setattr(compressor, "compress", _compress)
    c = Compressor(inputs[:1], formats="zip,tar", rounds=4, fix=True)
    assert set(c._used_formats) == {"tar"}
    check(Decompressor(c.archive).files, inputs[:1])


def test_interrupt(inputs, monkeypatch):
    def _pbar(n):
        for i in range(n):
            if i == 3:
                os.kill(os.getpid(), signal.SIGINT)
            yield i
    c = Compressor(inputs, rounds=10, pbar=_pbar, delete=True)
    assert c.interrupted and c.rounds == 3
    assert all(os.path.exists(p) for p in inputs)
    # the interrupt of an instance should not affect the next one
    d = Decompressor(c.archive)
    assert d.rounds == 3
    check(d.files, inputs)


def test_interrupt_during_first_round(inputs, monkeypatch):
    def _compress(archive, files, fmt):
        os.kill(os.getpid(), signal.SIGINT)
        raise PatoolError("killed")
    monkeypatch.setattr(compressor, "compress", _compress)
    c = Compressor(inputs, delete=True)
    assert c.interrupted and c.rounds == 0 and c.archive is None
    assert os.listdir(".") == [] and all(os.path.exists(p) for p in inputs)


def test_unrecognized_archives_are_discarded(inputs, monkeypatch):
    """ An archive whose format is not the expected one could not be decompressed. """
    def _compress(archive, files, fmt):
        base.compress(archive, files, "tar")
    monkeypatch.setattr(compressor, "compress", _compress)
    c = Compressor(inputs, formats="zip,tar", rounds=3, fix=True)
    assert set(c._used_formats) == {"tar"}


@pytest.mark.parametrize("error", [None, FileNotFoundError("tool"), subprocess.CalledProcessError(1, "tool")])
def test_tool_errors(tmp_path, monkeypatch, error):
    """ Errors of the tools are turned to PatoolError, as well as a missing result. """
    def _create_archive(archive, filenames, format=None, **kwargs):
        if error:
            raise error
    monkeypatch.setattr(base.patoolib, "create_archive", _create_archive)
    with pytest.raises(PatoolError):
        base.compress(str(tmp_path / "a.zip"), ["f"], "zip")


@pytest.mark.parametrize("public", [True, False])
def test_patool_versions(monkeypatch, public):
    """ The format is given through the public function if it supports this (Patool 5), the private one otherwise. """
    called = []

    def _new(archive, outdir=None, format=None, **kwargs):
        called.append(("new", format))

    def _old(archive, outdir=None, **kwargs):
        called.append(("old", None))
    monkeypatch.setattr(base.patoolib, "extract_archive", _new if public else _old)
    monkeypatch.setattr(base.patoolib, "_extract_archive", lambda a, format=None, **kw: called.append(("_", format)))
    base.decompress("a", "out", "zip")
    assert called == [("new" if public else "_", "zip")]


def test_thread(inputs):
    result = []
    t = threading.Thread(target=lambda: result.append(Decompressor(Compressor(inputs, rounds=2).archive).rounds))
    t.start()
    t.join()
    assert result == [2]


def test_not_an_archive(inputs):
    d = Decompressor(inputs[0], delete=True)
    assert d.rounds == 0 and d.files == {}
    assert os.path.exists(inputs[0]) and os.listdir(".") == []
    with pytest.raises(InvalidInput):
        Decompressor("does-not-exist")


def test_existing_files_are_kept(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    make_zip("a.zip", **{'same.txt': "same", 'other.txt': "new", 'sub__f.txt': "sub", 'link__g.txt': "g",
                         'link__new__h.txt': "h", 'file__i.txt': "i"})
    os.mkdir("elsewhere")
    os.symlink("elsewhere", "link")
    open("file", 'w').write("not a folder")
    open("same.txt", 'w').write("same")
    open("other.txt", 'w').write("old")
    d = Decompressor("a.zip")
    assert set(d.files) == {"same.txt", "other-1.txt", "sub/f.txt", "g.txt", "h.txt", "i.txt"}
    assert open("other.txt").read() == "old" and open("other-1.txt").read() == "new"
    assert os.listdir("elsewhere") == []


def test_multiple_archives(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    make_zip("1.zip", **{'f.txt': "one", 'same.txt': "same", 'empty.txt': ""})
    make_zip("2.zip", **{'f.txt': "two", 'same.txt': "same"})
    make_zip("a.zip", one=open("1.zip", 'rb').read(), two=open("2.zip", 'rb').read())
    d = Decompressor("a.zip")
    assert d.rounds == 3 and d.data == b""
    assert {k: v[1] for k, v in d.files.items()} == {'f.txt': 1, 'f-1.txt': 1, 'same.txt': 2, 'empty.txt': 1}


def test_display(tmp_path, monkeypatch, caplog):
    monkeypatch.chdir(tmp_path)
    make_zip("a.zip", **{'1.txt': "some text", '2.bin': b"\xff\xfe", '3.bin': b"\x01" * 10, '4.txt': ""})
    with caplog.at_level(logging.INFO):
        Decompressor("a.zip", display=True)
    assert [m for m in caplog.messages if ":" not in m] == \
           ["some text", "<<< Non-printable content >>>", "<<< Non-printable content >>>", ""]


def test_silent_and_temp_dir(inputs, tmp_path, caplog, capsys):
    parent = tmp_path / "new" / "temp"
    with caplog.at_level(logging.INFO):
        c = Compressor(inputs, rounds=2, silent=True, temp_dir=str(parent))
        Decompressor(c.archive, silent=True, temp_dir=str(parent))
    assert caplog.messages == [] and capsys.readouterr().out == ""
    assert os.listdir(parent) == []


def test_partial_extraction(tmp_path, monkeypatch):
    """ What could be extracted from a damaged archive is used, but the archive is kept. """
    monkeypatch.chdir(tmp_path)
    make_zip("a.zip", f="x")

    def _decompress(archive, outdir, fmt):
        base.decompress(archive, outdir, fmt)
        raise PatoolError("trailing garbage")
    monkeypatch.setattr("reccomp.decompressor.decompress", _decompress)
    d = Decompressor("a.zip", delete=True)
    assert d.rounds == 1 and set(d.files) == {"f"} and os.path.exists("a.zip")


def test_empty_archive(tmp_path, monkeypatch, caplog):
    monkeypatch.chdir(tmp_path)
    with tarfile.open("a.tar", 'w') as t:
        i = tarfile.TarInfo("folder")
        i.type, i.mode = tarfile.DIRTYPE, 0o755
        t.addfile(i)
    d = Decompressor("a.tar")
    assert d.rounds == 1 and d.files == {}
    assert "No file found in tar archive 'a.tar'" in caplog.messages


def test_interrupted_decompression(tmp_path, monkeypatch):
    """ The archives that are still to be decompressed are output as is. """
    monkeypatch.chdir(tmp_path)
    nested = gzip.compress(b"content")
    make_zip("a.zip", one=nested, two=nested + b"\0")

    def _decompress(archive, outdir, fmt):
        base.decompress(archive, outdir, fmt)
        os.kill(os.getpid(), signal.SIGINT)
    monkeypatch.setattr("reccomp.decompressor.decompress", _decompress)
    d = Decompressor("a.zip", delete=True)
    assert d.interrupted and d.rounds == 1 and set(d.files) == {"one", "two"}
    assert open("one", 'rb').read() == nested and os.path.exists("a.zip")


def test_archive_on_another_filesystem(tmp_path, monkeypatch):
    """ The input archive is copied when it cannot be linked to the temporary folder. """
    def _link(src, dst):
        raise OSError("Invalid cross-device link")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(os, "link", _link)
    make_zip("a.zip", f="x")
    assert set(Decompressor("a.zip").files) == {"f"} and os.path.exists("a.zip")


def test_shell_archives_are_not_executed(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    make_zip("a.zip", script=SHAR, shell="#!/bin/sh\ntouch pwned\n")
    d = Decompressor("a.zip", delete=True)
    assert d.rounds == 1 and set(d.files) == {"script", "shell"}
    assert not os.path.exists("pwned") and os.path.exists("a.zip")


def test_links_are_skipped(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with tarfile.open("a.tar", 'w') as t:
        for name, target in [("link", "/etc/passwd"), ("folder", "/etc")]:
            i = tarfile.TarInfo(name)
            i.type, i.linkname = tarfile.SYMTYPE, target
            t.addfile(i)
        i = tarfile.TarInfo("f.txt")
        i.size = 1
        t.addfile(i, io.BytesIO(b"x"))
    assert set(Decompressor("a.tar").files) == {"f.txt"}


def test_archive_that_contains_itself(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    make_zip("a.zip", f="x")

    def _decompress(archive, outdir, fmt):
        with open(archive, 'rb') as src, open(os.path.join(outdir, "quine.zip"), 'wb') as dst:
            dst.write(src.read())
    monkeypatch.setattr("reccomp.decompressor.decompress", _decompress)
    d = Decompressor("a.zip")
    assert d.rounds == 1 and set(d.files) == {"quine.zip"}


def test_damaged_nested_archive_is_output(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    make_zip("a.zip", **{'bad.gz': b"\x1f\x8b\x08\x00" + b"\xff" * 30})
    d = Decompressor("a.zip", delete=True)
    assert set(d.files) == {"bad.gz"} and os.path.exists("a.zip")


def test_command_line_tools(inputs):
    env = {**os.environ, 'PYTHONPATH': os.path.dirname(os.path.dirname(base.__file__))}

    def _run(tool, *args):
        return subprocess.run([sys.executable, "-m", f"reccomp.{tool}", *args], stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, encoding="utf-8", env=env)
    p = _run("rec_comp", *inputs, "-r", "4", "-n", "12", "-f", "tar,zip", "-d", "--data", "secret", "--no-error")
    assert p.returncode == 0, p.stdout
    name, = os.listdir(".")
    assert len(name) == 12 and not any(os.path.exists(i) for i in inputs)
    p = _run("rec_decomp", name, "-p", "-d")
    assert p.returncode == 0, p.stdout
    assert "Rounds : 4" in p.stdout and "secret" in p.stdout and "hello" in p.stdout and "Non-printable" in p.stdout
    assert set(os.listdir(".")) == {"file1.txt", "file2.bin"}
    assert _run("rec_decomp", "file1.txt").returncode == 1
    assert _run("rec_comp", "file1.txt", "-f", "bad").returncode == 2
    assert _run("rec_decomp", "does-not-exist").returncode == 2
