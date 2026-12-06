"""Step 6: Python → ΓΛΩΣΣΑ++, and round trips in both directions.

1. ΓΛΩΣΣΑ → Python → ΓΛΩΣΣΑ++ gives the program back, as the printer writes it
   (layout only may differ: indentation, Ή/Η, ←/<-, curly quotes).
2. Python → ΓΛΩΣΣΑ++ → Python gives the same Python (same syntax tree, same comments).
"""

import ast
import io
import tokenize
from pathlib import Path

import pytest

from glossapp.from_python import FromPythonError, from_python
from glossapp.parser import parse
from glossapp.printer import to_glossa
from glossapp.to_python import to_python

TESTS = Path(__file__).parent
EXAMPLES = TESTS.parent / 'examples'
CORPUS = sorted(EXAMPLES.glob('**/*.glo'))


@pytest.mark.parametrize('path', CORPUS, ids=[p.stem for p in CORPUS])
def test_printer_keeps_the_meaning(path):
    src = path.read_text(encoding='utf-8')
    assert to_python(to_glossa(parse(src))) == to_python(src)


@pytest.mark.parametrize('path', CORPUS, ids=[p.stem for p in CORPUS])
def test_glossa_python_glossa(path):
    src = path.read_text(encoding='utf-8')
    assert from_python(to_python(src)) == to_glossa(parse(src))


def comments(source):
    return [t.string for t in tokenize.generate_tokens(io.StringIO(source).readline)
            if t.type == tokenize.COMMENT]


PYTHON = {
    'sklearn': '''
from sklearn.neighbors import KNeighborsClassifier

# ύψος και βάρος
X = [[190, 80], [160, 50], [185, 85], [155, 45]]
y = [1, 0, 1, 0]
model = KNeighborsClassifier(n_neighbors=3)
model.fit(X, y)  # εκπαίδευση
print('Ακρίβεια:', model.score(X, y))
print(model.predict([[180, 75]]))
''',
    'random_statistics': '''
import random
import statistics

random.seed(1)
grades = []
for i in range(5):
    grades.append(random.randint(10, 20))
print(statistics.mean(grades), len(grades), sum(grades))
''',
    'functions_dicts_loops': '''
def factorial(n):
    if n == 0:
        return 1
    return n * factorial(n - 1)


def greet(name):
    print('Γεια', name)


ages = {'Άννα': 16, 'Νίκος': 17}
total = 0
for name in ages:
    total = total + ages[name]
k = 0
while k < 3:
    k = k + 1
    if k == 2:
        continue
    print(k, factorial(k))
greet('Άννα')
print(total)
''',
    'numpy': '''
import numpy as np

a = np.array([1, 2, 3])
print(a.mean(), a.shape, a.sum())
''',
    'loop_variable_used_after': '''
for i in range(1, 4):
    print(i)
print(i)
''',
    'five_features_of_nov_30': '''
pairs = {'Άννα': 18, 'Νίκος': 15}
for name, grade in pairs.items():
    print(name + ': ' + str(grade))
letters = ['α', 'β', 'γ', 'δ']
print(letters[1:3], letters[:2], letters[2:])
best = None
if best == None:
    print(sorted(letters, key=len))
''',
    'nested_if_in_else': '''
x = 5
if x > 3:
    print('big')
else:
    if x > 1:
        print('medium')
    else:
        print('small')
''',
}


@pytest.mark.parametrize('name', sorted(PYTHON))
def test_python_glossa_python(name):
    src = PYTHON[name].lstrip()
    glossa = from_python(src)
    back = to_python(glossa, plus=True)
    assert ast.dump(ast.parse(back)) == ast.dump(ast.parse(src)), glossa
    assert comments(back) == comments(src)
    assert from_python(back) == glossa          # stable after one pass


def test_greek_names_by_default_english_on_request():
    src = PYTHON['sklearn'].lstrip()
    greek = from_python(src)
    # model is a dictionary variable name, so it becomes μοντέλο; X and y stay
    assert 'μοντέλο.ΕΚΠΑΙΔΕΥΣΕ(X, y)' in greek and 'μοντέλο.ΑΚΡΙΒΕΙΑ(X, y)' in greek
    assert ast.dump(ast.parse(to_python(greek, plus=True))) == ast.dump(ast.parse(src))
    english = from_python(src, greek=False)
    assert 'model.fit(X, y)' in english
    assert ast.dump(ast.parse(to_python(english, plus=True))) == ast.dump(ast.parse(src))


def test_greek_library_names():
    g = from_python(PYTHON['random_statistics'].lstrip())
    assert 'ΧΡΗΣΗ ΤΥΧΑΙΟ' in g and 'ΤΥΧΑΙΟ.ΤΥΧΑΙΟΣ_ΑΚΕΡΑΙΟΣ(10, 20)' in g
    assert 'ΣΤΑΤΙΣΤΙΚΗ.ΜΕΣΟΣ_ΟΡΟΣ(βαθμοί)' not in g   # names stay as written
    assert 'ΣΤΑΤΙΣΤΙΚΗ.ΜΕΣΟΣ_ΟΡΟΣ(grades)' in g and 'ΜΗΚΟΣ(grades)' in g


def test_python_for_becomes_glossa_for():
    g = from_python(PYTHON['random_statistics'].lstrip())
    assert 'ΓΙΑ i ΑΠΟ 0 ΜΕΧΡΙ 4' in g
    g = from_python(PYTHON['loop_variable_used_after'].lstrip())
    assert 'ΓΙΑ_ΚΑΘΕ i ΣΤΟ ΕΥΡΟΣ(1, 4)' in g     # i is read after the loop: keep Python's meaning


@pytest.mark.parametrize('src, words', [
    ('x = 1\nx += 1\n', '+='),
    ('class A:\n    pass\n', 'κλάση'),
    ("x = 1\nprint(f'{x}')\n", 'f-string'),
    ('s = [i for i in range(3)]\n', 'comprehension'),
    ('t = (1, 2)\n', 'tuple'),
    ('x = 2\nprint(1 < x < 3)\n', 'διπλή σύγκριση'),
    ('try:\n    pass\nexcept Exception:\n    pass\n', 'try'),
])
def test_unsupported_python_has_a_greek_message(src, words):
    with pytest.raises(FromPythonError) as e:
        from_python(src)
    assert words in e.value.message, e.value.message


def test_standalone_python_needs_no_glossapp():
    import contextlib
    import io as _io
    import sys
    src = (EXAMPLES / 'vathmoi.glo').read_text(encoding='utf-8')
    code = to_python(src, standalone=True)
    assert 'glossapp' not in code
    inp = (EXAMPLES / 'vathmoi.in').read_text(encoding='utf-8')
    out = _io.StringIO()
    old = sys.stdin
    sys.stdin = _io.StringIO(inp)
    try:
        with contextlib.redirect_stdout(out):
            exec(compile(code, 'standalone', 'exec'), {'__name__': '__main__'})
    finally:
        sys.stdin = old
    assert out.getvalue() == (EXAMPLES / 'vathmoi.out').read_text(encoding='utf-8')


def test_cli_from_py(tmp_path, capsys):
    from glossapp.cli import main
    f = tmp_path / 'π.py'
    f.write_text("import random\nprint(random.choice([1]))\n", encoding='utf-8')
    assert main(['from-py', str(f)]) == 0
    assert 'ΤΥΧΑΙΟ.ΕΠΙΛΟΓΗ([1])' in capsys.readouterr().out


def test_python_prints_of_reals_and_logical_values_stay_exact():
    src = "x = 0.5\nprint(x * 2, 2 in [1, 2], None)\n"
    assert ast.dump(ast.parse(to_python(from_python(src), plus=True))) == ast.dump(ast.parse(src))


def test_python_names_that_differ_only_in_case_stay_two_names():
    from glossapp import from_python
    src = "X = [1, 2]\nx = 5\nprint(X, x)\n"
    g = from_python(src)
    assert 'x_2' in g
    from glossapp import run_with_input
    assert run_with_input(g, plus=True) == '[1, 2] 5\n'


def test_write_space_written_in_the_program_stays():
    """ΓΡΑΨΕ 5, ' ', 6 and ΓΡΑΨΕ 5, 6 print the same, but each comes back as written."""
    for body in ("ΓΡΑΨΕ 5, ' ', 6", 'ΓΡΑΨΕ 5, 6', "ΓΡΑΨΕ 'α ', 5, ' β'"):
        src = f'ΠΡΟΓΡΑΜΜΑ Τ\nΑΡΧΗ\n  {body}\nΤΕΛΟΣ_ΠΡΟΓΡΑΜΜΑΤΟΣ\n'
        assert from_python(to_python(src)) == to_glossa(parse(src))


def test_rounded_real_comparisons_come_back_plain():
    src = ('ΠΡΟΓΡΑΜΜΑ Τ\nΜΕΤΑΒΛΗΤΕΣ\n  ΠΡΑΓΜΑΤΙΚΕΣ: χ\nΑΡΧΗ\n  χ <- 0.1 + 0.2\n'
           '  ΑΝ χ = 0.3 ΤΟΤΕ\n    ΓΡΑΨΕ χ\n  ΤΕΛΟΣ_ΑΝ\nΤΕΛΟΣ_ΠΡΟΓΡΑΜΜΑΤΟΣ\n')
    assert 'round(χ, 8) == round(0.3, 8)' in to_python(src)
    assert from_python(to_python(src)) == to_glossa(parse(src))
