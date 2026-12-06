"""Reading and writing program files.

The interpreters teachers use on Windows save ΓΛΩΣΣΑ files as UTF-16
(little-endian, with a byte order mark) and Windows line endings, and open
plain UTF-8 files as garbage. glossapp reads any of these, and writes files
for teachers in that format.
"""

from __future__ import annotations

import codecs

WINDOWS_ENCODING = 'utf-16'     # Python writes little-endian with a BOM on every platform we use
WINDOWS_NEWLINE = '\r\n'


def decode(data: bytes) -> str:
    """Text of a program file: UTF-16 or UTF-8 by its byte order mark, else
    UTF-8, else the old Greek Windows code page (cp1253). Line endings become \\n."""
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        text = data.decode('utf-16')
    elif data.startswith(codecs.BOM_UTF8):
        text = data.decode('utf-8-sig')
    else:
        try:
            text = data.decode('utf-8')
        except UnicodeDecodeError:
            text = data.decode('cp1253')
    return text.replace('\r\n', '\n').replace('\r', '\n')


def read_program(path: str) -> str:
    with open(path, 'rb') as f:
        return decode(f.read())


def encode_for_windows(text: str) -> bytes:
    """UTF-16 little-endian with a BOM and \\r\\n line endings."""
    text = text.replace('\r\n', '\n').replace('\n', WINDOWS_NEWLINE)
    return codecs.BOM_UTF16_LE + text.encode('utf-16-le')


def write_program(path: str, text: str, windows: bool = True) -> None:
    """Write a program file. windows=True: the teachers' format (UTF-16, \\r\\n);
    windows=False: plain UTF-8 with \\n, as the repository keeps its tests."""
    data = encode_for_windows(text) if windows else text.replace('\r\n', '\n').encode('utf-8')
    with open(path, 'wb') as f:
        f.write(data)
