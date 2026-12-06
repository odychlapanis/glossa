"""Every example in examples/ prints its expected output."""

from pathlib import Path

import pytest

from glossapp import run_with_input

EXAMPLES = sorted((Path(__file__).parent.parent / 'examples').glob('**/*.glo'))


def read(path):
    return path.read_text(encoding='utf-8')


@pytest.mark.parametrize('path', EXAMPLES, ids=[p.stem for p in EXAMPLES])
def test_example(path):
    inp = path.with_suffix('.in')
    got = run_with_input(read(path), read(inp) if inp.exists() else '')
    assert got == read(path.with_suffix('.out'))
