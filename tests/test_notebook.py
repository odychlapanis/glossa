"""ΓΛΩΣΣΑ cells in IPython (Jupyter, Colab), run in a real IPython shell."""

import pytest

IPython = pytest.importorskip('IPython')
from IPython.core.interactiveshell import InteractiveShell  # noqa: E402

import glossapp  # noqa: E402
from glossapp import notebook  # noqa: E402

PROGRAM = '''ΠΡΟΓΡΑΜΜΑ Δοκιμή
ΜΕΤΑΒΛΗΤΕΣ
  ΑΚΕΡΑΙΕΣ: χ
ΑΡΧΗ
  χ <- 5
  ΓΡΑΨΕ 'Είναι:', χ, χ / 2
ΤΕΛΟΣ_ΠΡΟΓΡΑΜΜΑΤΟΣ
'''


@pytest.fixture
def shell():
    InteractiveShell.clear_instance()
    sh = InteractiveShell.instance()
    notebook._notebook = None
    glossapp.load_ipython_extension(sh)
    yield sh
    InteractiveShell.clear_instance()


def test_a_glossa_cell_runs_as_the_book(shell, capsys):
    assert shell.run_cell(PROGRAM).success
    assert capsys.readouterr().out == 'Είναι:5 2.50\n'


def test_the_book_takes_only_glossa(shell, capsys):
    result = shell.run_cell('print(1 + 1)')
    assert not result.success
    assert 'Traceback' not in capsys.readouterr().err
    assert shell.run_cell('import glossapp').success      # "run all" from the top


def test_python_cells_stay_python_in_glossa_plus(shell, capsys):
    shell.run_cell('%glossa ΓΛΩΣΣΑ++')
    capsys.readouterr()
    shell.run_cell('για = 3\nprint(για + 1)')
    shell.run_cell('ΑΝ = 2\nprint(ΑΝ)')
    assert capsys.readouterr().out == '4\n2\n'


def test_glossa_plus_on_request_and_shared_variables(shell, capsys):
    shell.run_cell('%glossa ΓΛΩΣΣΑ++')
    assert shell.run_cell("ΧΡΗΣΗ ΜΑΘΗΜΑΤΙΚΑ\nβαθμοί <- [12, 18, 15]\nΓΡΑΨΕ ΜΗΚΟΣ(βαθμοί), 0.1 + 0.2").success
    shell.run_cell('print(sum(βαθμοί))')
    out = capsys.readouterr().out
    assert out.endswith('3 0.30000000000000004\n45\n')
    shell.run_cell('%glossa βιβλίο')   # our words read in any case
    assert notebook._notebook.plus is False


def test_errors_in_greek_without_a_traceback(shell, capsys):
    result = shell.run_cell('ΠΡΟΓΡΑΜΜΑ Λ\nΑΡΧΗ\n  ΓΡΑΨΕ 1 / 0\nΤΕΛΟΣ_ΠΡΟΓΡΑΜΜΑΤΟΣ\n')
    assert not result.success
    err = capsys.readouterr().err
    assert 'Γραμμή 3: διαίρεση με το μηδέν' in err and 'Traceback' not in err


def test_cell_magic_and_showing_the_python(shell, capsys):
    shell.run_cell('%glossa ΓΛΩΣΣΑ++')
    shell.run_cell("%%glossa\nΓΡΑΨΕ 'γεια'")
    shell.run_cell('%glossa PYTHON')
    out = capsys.readouterr().out
    assert "γεια\n" in out and "print('γεια')" in out


def test_read_uses_input(shell, capsys, monkeypatch):
    monkeypatch.setattr('builtins.input', lambda *a: '7')
    shell.run_cell('ΠΡΟΓΡΑΜΜΑ Δ\nΜΕΤΑΒΛΗΤΕΣ\n  ΑΚΕΡΑΙΕΣ: ν\nΑΡΧΗ\n  ΔΙΑΒΑΣΕ ν\n  ΓΡΑΨΕ ν * 2\nΤΕΛΟΣ_ΠΡΟΓΡΑΜΜΑΤΟΣ')
    assert capsys.readouterr().out.endswith('14\n')


def test_glossa_plus_cell_starting_with_an_assignment(shell, capsys):
    shell.run_cell('%glossa ΓΛΩΣΣΑ++')
    assert shell.run_cell("β <- [1, 2, 3]\nΓΡΑΨΕ ΜΗΚΟΣ(β)").success
    assert shell.run_cell('print(max(β))').success
    assert capsys.readouterr().out.endswith('3\n3\n')
