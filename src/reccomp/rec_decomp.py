# -*- coding: UTF-8 -*-
from tinyscript import *

from reccomp import Decompressor, InvalidInput
from reccomp.__info__ import *


__script__ = "rec-decomp"
__training__ = "ZSIS CTF - Trivia - Shining (4 points)"
__examples__ = ["archive.zip", "archive.zip -d", "archive.zip -p"]
__doc__ = """
This tool allows to recursively decompress an archive relying on Patool, a Python library supporting various archive
 formats.

Note: Password-protected archives are not supported ; these are left as is.
"""


def main():
    parser.add_argument("archive", type=ts.file_exists, help="input archive")
    parser.add_argument("-d", dest="delete", action="store_true", help="delete input archive")
    parser.add_argument("-p", dest="display", action="store_true", help="print resulting file, if possible")
    parser.add_argument("--unsafe", action="store_true",
                        help="also extract shell archives, which EXECUTES the code they contain")
    initialize(add_time=True)
    try:
        d = Decompressor(args.archive, display=args.display, delete=args.delete, unsafe=args.unsafe, logger=logger)
    except InvalidInput as e:
        logger.error(str(e))
        sys.exit(2)
    sys.exit(0 if d.rounds > 0 and not d.interrupted else 1)


if __name__ == '__main__':
    main()
