"""Program files in the format teachers' Windows interpreters use."""

import codecs
from pathlib import Path

from glossapp.cli import main
from glossapp.files import decode, encode_for_windows

UPLOADED = 'ΠΡΟΓΡΑΜΜΑ Φρούτα\nΑΡΧΗ\n  ΓΡΑΨΕ \'μήλο\'\nΤΕΛΟΣ_ΠΡΟΓΡΑΜΜΑΤΟΣ\n'


def test_windows_format_is_utf16_with_bom_and_crlf():
    data = encode_for_windows(UPLOADED)
    assert data.startswith(codecs.BOM_UTF16_LE)
    assert '\r\n'.encode('utf-16-le') in data
    assert decode(data) == UPLOADED


def test_every_format_reads_the_same():
    for data in (UPLOADED.encode('utf-8'), codecs.BOM_UTF8 + UPLOADED.encode('utf-8'),
                 encode_for_windows(UPLOADED), UPLOADED.replace('\n', '\r\n').encode('cp1253')):
        assert decode(data) == UPLOADED


def test_run_reads_a_windows_file(tmp_path, capsys):
    f = tmp_path / 'φρούτα.glo'
    f.write_bytes(encode_for_windows(UPLOADED))
    assert main(['run', str(f)]) == 0
    assert capsys.readouterr().out == 'μήλο\n'


def test_export_writes_windows_files(tmp_path):
    src = tmp_path / 'a.glo'
    src.write_text(UPLOADED, encoding='utf-8')
    out = tmp_path / 'out'
    assert main(['export', str(src), '--out', str(out)]) == 0
    data = (out / 'a.glo').read_bytes()
    assert data.startswith(codecs.BOM_UTF16_LE) and decode(data) == UPLOADED
