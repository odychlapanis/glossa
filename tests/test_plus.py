"""ΓΛΩΣΣΑ++: the extensions of docs/GLOSSA_PP_BUILD.md, "Scope of ΓΛΩΣΣΑ++ (version 1)"."""

from pathlib import Path

import re

import pytest

from glossapp import run_with_input, to_python
from glossapp.errors import GlossaError

TESTS = Path(__file__).parent


def plus(body, head='', subs='', decls=''):
    return f'{head}ΠΡΟΓΡΑΜΜΑ Τ\n{decls}ΑΡΧΗ\n{body}\nΤΕΛΟΣ_ΠΡΟΓΡΑΜΜΑΤΟΣ\n{subs}'


def out(body, inp='', **kw):
    return run_with_input(plus(body, **kw), inp, plus=True)


def py(body, **kw):
    return to_python(plus(body, **kw), plus=True)


# ---- every ΓΛΩΣΣΑ program is ΓΛΩΣΣΑ++ ----

CORPUS = [p for p in sorted((TESTS.parent / 'examples').glob('**/*.glo'))
          if p.with_suffix('.out').exists()]


@pytest.mark.parametrize('path', CORPUS, ids=[p.stem for p in CORPUS])
def test_glossa_programs_run_the_same_as_glossa_plus(path):
    """Same output in both modes, apart from how ΓΡΑΨΕ writes logical values and
    reals (2 decimals in plain ΓΛΩΣΣΑ), and the spaces between ΓΡΑΨΕ items: ΓΛΩΣΣΑ++ prints as Python (True, a space
    between items), plain ΓΛΩΣΣΑ as the book (ΑΛΗΘΗΣ, a space only between two numbers)."""
    inp = path.with_suffix('.in')
    text = inp.read_text(encoding='utf-8') if inp.exists() else ''
    expected = path.with_suffix('.out').read_text(encoding='utf-8')
    expected = expected.replace('ΑΛΗΘΗΣ', 'True').replace('ΨΕΥΔΗΣ', 'False')
    got = run_with_input(path.read_text(encoding='utf-8'), text, plus=True)
    got = re.sub(r'\d+\.\d+', lambda m: f'{float(m.group()):.2f}', got)
    assert got.replace(' ', '') == expected.replace(' ', '')


# ---- libraries ----

def test_imports_and_greek_method_names():
    head = 'ΧΡΗΣΗ statistics ΩΣ στατ\nΑΠΟ math ΧΡΗΣΗ sqrt, pi ΩΣ π\n'
    body = 'λ <- [2, 4, 9]\nΓΡΑΨΕ στατ.μέσος_όρος(λ), στατ.διάμεσος(λ), sqrt(16), round(π, 2)'
    assert out(body, head=head) == '5 4 4.0 3.14\n'
    code = py(body, head=head)
    assert 'import statistics as στατ' in code and 'from math import sqrt, pi as π' in code
    assert 'στατ.mean(λ)' in code and 'στατ.median(λ)' in code


def test_sklearn_example_of_the_proposal():
    pytest.importorskip('sklearn')
    head = 'ΧΡΗΣΗ sklearn.neighbors ΩΣ γειτονες\n'
    body = ('Χ <- [[190, 80], [160, 50], [185, 85], [155, 45]]\nΥ <- [1, 0, 1, 0]\n'
            'μοντελο <- γειτονες.KNeighborsClassifier(n_neighbors = 3)\n'
            'μοντελο.εκπαιδευσε(Χ, Υ)\n'
            "ΓΡΑΨΕ 'Ακρίβεια:', μοντελο.ακριβεια(Χ, Υ), μοντελο.προβλεψε([[180, 75]])[0]")
    assert out(body, head=head) == 'Ακρίβεια: 1.0 1\n'
    code = py(body, head=head)
    assert 'KNeighborsClassifier(n_neighbors=3)' in code and 'model.fit(Χ, Υ)' in code   # μοντέλο is model in Python (names.yaml, variables)


def test_names_not_in_the_dictionary_pass_through():
    assert 'λ.copy()' in py('λ <- [1]\nμ <- λ.copy()')


def test_greek_builtins():
    assert out('λ <- [3, 1, 2]\nΓΡΑΨΕ ΜΗΚΟΣ(λ), ΑΘΡΟΙΣΜΑ(λ), ΜΕΓΙΣΤΟ(λ), ΤΑΞΙΝΟΜΗΜΕΝΗ(λ)') == '3 6 3 [1, 2, 3]\n'


# ---- lists, dictionaries, loops ----

def test_lists_and_dictionaries_index_from_zero():
    body = "λ <- [10, 20, 30]\nδ <- {'α': 1, 'β': 2}\nλ[0] <- 5\nδ['γ'] <- 3\nΓΡΑΨΕ λ[0], λ[2], δ['β'], ΜΗΚΟΣ(δ)"
    assert out(body) == '5 30 2 3\n'


def test_declared_arrays_still_start_at_one():
    assert out('Α[1] <- 7\nΓΡΑΨΕ Α[1]', decls='ΜΕΤΑΒΛΗΤΕΣ\n ΑΚΕΡΑΙΕΣ: Α[3]\n') == '7\n'


def test_index_base_zero():
    head = 'ΔΕΙΚΤΕΣ_ΑΠΟ 0\n'
    decls = 'ΜΕΤΑΒΛΗΤΕΣ\n ΑΚΕΡΑΙΕΣ: Α[3], ι\n'
    body = 'ΓΙΑ ι ΑΠΟ 0 ΜΕΧΡΙ 2\n Α[ι] <- ι * 10\nΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ\nΓΡΑΨΕ Α[0], Α[2]'
    assert out(body, head=head, decls=decls) == '0 20\n'
    assert 'Α[ι] = ι * 10' in py(body, head=head, decls=decls)
    with pytest.raises(GlossaError) as e:
        out('Α[3] <- 1', head=head, decls=decls)
    assert 'ο δείκτης 3 είναι έξω από τα όρια του πίνακα (0 έως 2)' in str(e.value)


def test_for_each_break_continue():
    body = ('ΓΙΑ_ΚΑΘΕ χ ΣΤΟ [1, 2, 3, 4, 5]\n ΑΝ χ = 2 ΤΟΤΕ\n  ΣΥΝΕΧΙΣΕ\n ΤΕΛΟΣ_ΑΝ\n'
            ' ΑΝ χ = 4 ΤΟΤΕ\n  ΔΙΑΚΟΠΗ\n ΤΕΛΟΣ_ΑΝ\n ΓΡΑΨΕ χ\nΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ')
    assert out(body) == '1\n3\n'
    assert out("ΓΙΑ_ΚΑΘΕ γ ΣΤΟ 'αβ'\n ΓΡΑΨΕ γ\nΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ") == 'α\nβ\n'


def test_continue_in_a_for_loop_written_as_while_still_steps():
    body = 'σ <- 0\nΓΙΑ ι ΑΠΟ 1 ΜΕΧΡΙ 5\n ΑΝ ι = 3 ΤΟΤΕ\n  ΣΥΝΕΧΙΣΕ\n ΤΕΛΟΣ_ΑΝ\n σ <- σ + ι\nΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ\nΓΡΑΨΕ σ, ι'
    assert out(body) == '12 6\n'


def test_continue_in_repeat_until_still_tests_the_condition():
    body = 'ι <- 0\nΑΡΧΗ_ΕΠΑΝΑΛΗΨΗΣ\n ι <- ι + 1\n ΣΥΝΕΧΙΣΕ\nΜΕΧΡΙΣ_ΟΤΟΥ ι >= 3\nΓΡΑΨΕ ι'
    assert out(body) == '3\n'


def test_break_in_while():
    assert out('ι <- 0\nΟΣΟ ΑΛΗΘΗΣ ΕΠΑΝΑΛΑΒΕ\n ι <- ι + 1\n ΑΝ ι = 4 ΤΟΤΕ\n  ΔΙΑΚΟΠΗ\n ΤΕΛΟΣ_ΑΝ\n'
               'ΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ\nΓΡΑΨΕ ι') == '4\n'


# ---- subprograms ----

def test_return_and_untyped_function():
    subs = 'ΣΥΝΑΡΤΗΣΗ Μέγιστο(α, β)\nΑΡΧΗ\n ΑΝ α > β ΤΟΤΕ\n  ΕΠΙΣΤΡΕΨΕ α\n ΤΕΛΟΣ_ΑΝ\n ΕΠΙΣΤΡΕΨΕ β\nΤΕΛΟΣ_ΣΥΝΑΡΤΗΣΗΣ\n'
    assert out('ΓΡΑΨΕ Μέγιστο(3, 8), Μέγιστο(9, 2)', subs=subs) == '8 9\n'
    assert 'def Μέγιστο(α, β):' in py('ΓΡΑΨΕ Μέγιστο(3, 8)', subs=subs)


def test_return_in_typed_function_and_procedure():
    subs = ('ΣΥΝΑΡΤΗΣΗ Δ(ν): ΑΚΕΡΑΙΑ\nΜΕΤΑΒΛΗΤΕΣ\n ΑΚΕΡΑΙΕΣ: ν\nΑΡΧΗ\n ΕΠΙΣΤΡΕΨΕ 2 * ν\nΤΕΛΟΣ_ΣΥΝΑΡΤΗΣΗΣ\n'
            'ΔΙΑΔΙΚΑΣΙΑ Π(α, β)\nΑΡΧΗ\n β <- α\n ΑΝ α > 0 ΤΟΤΕ\n  ΕΠΙΣΤΡΕΨΕ\n ΤΕΛΟΣ_ΑΝ\n β <- 0\nΤΕΛΟΣ_ΔΙΑΔΙΚΑΣΙΑΣ\n')
    assert out('ΚΑΛΕΣΕ Π(5, χ)\nΚΑΛΕΣΕ Π(-1, ψ)\nΓΡΑΨΕ Δ(4), χ, ψ', subs=subs) == '8 5 0\n'


# ---- variables without declarations ----

def test_undeclared_variables_get_their_type_from_use():
    code = py('σ <- 0\nΓΙΑ ι ΑΠΟ 1 ΜΕΧΡΙ 3\n σ <- σ + ι\nΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ\nΓΡΑΨΕ σ')
    assert 'for ι in range(1, 4):' in code


def test_read_without_declaration_guesses_the_type():
    assert out('ΔΙΑΒΑΣΕ α, β, γ\nΓΡΑΨΕ α + 1, β * 2, γ', '4\n1.5\nκείμενο\n') == '5 3.0 κείμενο\n'


def test_declared_variables_keep_their_checks():
    with pytest.raises(GlossaError) as e:
        to_python(plus('Σ <- 2.5', decls='ΜΕΤΑΒΛΗΤΕΣ\n ΑΚΕΡΑΙΕΣ: Σ\n'), plus=True)
    assert 'πραγματική τιμή στη Σ' in e.value.message


def test_python_division_operators():
    assert out('ΓΡΑΨΕ -7 pDIV 2, -7 pMOD 2, -7 DIV 2, -7 MOD 2') == '-4 1 -3 -1\n'


def test_comments_and_keyword_argument_spacing():
    code = py('λ <- ΤΑΞΙΝΟΜΗΜΕΝΗ([3, 1], reverse = ΑΛΗΘΗΣ)  ! φθίνουσα')
    assert 'λ = sorted([3, 1], reverse=True)  # φθίνουσα' in code


# ---- mistakes ----

@pytest.mark.parametrize('src, words', [
    (plus('ΓΡΑΨΕ χ'), 'η μεταβλητή χ δεν έχει δηλωθεί ούτε παίρνει τιμή'),
    (plus('ΔΙΑΚΟΠΗ'), 'η ΔΙΑΚΟΠΗ γράφεται μέσα σε επανάληψη'),
    (plus('ΕΠΙΣΤΡΕΨΕ 1'), 'το ΕΠΙΣΤΡΕΨΕ γράφεται μέσα σε ΣΥΝΑΡΤΗΣΗ ή ΔΙΑΔΙΚΑΣΙΑ'),
    (plus('ΓΙΑ_ΚΑΘΕ χ ΣΤΟ 5\nΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ'), 'η ΓΙΑ_ΚΑΘΕ διατρέχει λίστα'),
    (plus('ΓΙΑ_ΚΑΘΕ χ ΑΠΟ [1]\nΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ'), 'γράψτε ΓΙΑ_ΚΑΘΕ χ ΣΤΟ λίστα'),
    (plus('λ <- f(κ = 1, 2)'), 'οι ονομαστικές παράμετροι (όνομα = τιμή) γράφονται τελευταίες'),
    (plus('ΔΕΙΚΤΕΣ_ΑΠΟ 1'), 'το ΔΕΙΚΤΕΣ_ΑΠΟ γράφεται στην αρχή, πριν από το ΠΡΟΓΡΑΜΜΑ'),
    (plus('ΓΡΑΨΕ 1', head='ΔΕΙΚΤΕΣ_ΑΠΟ 2\n'), 'μετά το ΔΕΙΚΤΕΣ_ΑΠΟ γράφεται 0 ή 1'),
    (plus('ΓΡΑΨΕ Φ(κ = 1)', subs='ΣΥΝΑΡΤΗΣΗ Φ(κ)\nΑΡΧΗ\n ΕΠΙΣΤΡΕΨΕ κ\nΤΕΛΟΣ_ΣΥΝΑΡΤΗΣΗΣ\n'),
     'δεν δέχεται ονομαστικές παραμέτρους'),
])
def test_plus_mistakes(src, words):
    with pytest.raises(GlossaError) as e:
        to_python(src, plus=True)
    assert words in e.value.message, e.value.message


def test_plain_glossa_rejects_glossa_plus():
    with pytest.raises(GlossaError) as e:
        to_python(plus('ΓΡΑΨΕ 1', head='ΧΡΗΣΗ math\n'))
    assert 'ανήκει στη ΓΛΩΣΣΑ++' in e.value.message
    with pytest.raises(GlossaError) as e:
        to_python(plus('χ <- 1'))
    assert 'η μεταβλητή χ δεν έχει δηλωθεί' in e.value.message


# ---- how the dictionary writes names ----

def test_commands_in_capitals_and_either_case_accepted():
    pytest.importorskip('sklearn')
    head = 'ΧΡΗΣΗ sklearn.neighbors ΩΣ γειτονες\n'
    body = ('Χ <- [[1], [2], [8], [9]]\nΥ <- [0, 0, 1, 1]\n'
            'μοντελο <- γειτονες.KNeighborsClassifier(n_neighbors = 1)\n'
            'μοντελο.ΕΚΠΑΙΔΕΥΣΕ(Χ, Υ)\n'
            'ΓΡΑΨΕ μοντελο.ΠΡΟΒΛΕΨΕ([[7]])[0], μοντελο.προβλέψε([[2]])[0]')
    assert out(body, head=head) == '1 0\n'


def test_dictionary_spelling_rule():
    """Commands in capitals without accents, like ΓΡΑΨΕ; properties in lower case."""
    import yaml
    from glossapp.lexer import KEYWORDS, canonical
    data = yaml.safe_load((TESTS.parent / 'glossapp' / 'names.yaml').read_text(encoding='utf-8'))
    properties = {'σχήμα'}
    for section in ('builtins', 'methods'):
        for name in data[section]:
            if name in properties:
                assert name == name.lower()
            else:
                assert name == canonical(name), f'{name} should be {canonical(name)}'
            assert canonical(name) not in KEYWORDS, f'{name} is a ΓΛΩΣΣΑ keyword'


def test_dictionary_names_in_any_case_and_without_accents():
    head = 'ΧΡΗΣΗ statistics ΩΣ στατ\n'
    assert out('λ <- [1, 2, 6]\nΓΡΑΨΕ στατ.ΜΕΣΟΣ_ΟΡΟΣ(λ), στατ.μέσος_όρος(λ), στατ.Μεσος_Ορος(λ)', head=head) == '3 3 3\n'


def test_greek_library_names():
    head = 'ΧΡΗΣΗ ΤΥΧΑΙΟ\nΑΠΟ ΜΑΘΗΜΑΤΙΚΑ ΧΡΗΣΗ sqrt\nΑΠΟ ΤΥΧΑΙΟ ΧΡΗΣΗ ΑΝΑΚΑΤΕΨΕ\n'
    body = ("ΤΥΧΑΙΟ.seed(1)\nχρώματα <- ['κόκκινο', 'πράσινο', 'μπλε']\n"
            'χ <- ΤΥΧΑΙΟ.ΕΠΙΛΟΓΗ(χρώματα)\nΑΝΑΚΑΤΕΨΕ(χρώματα)\n'
            'ΓΡΑΨΕ χ ΣΤΟ χρώματα, ΜΗΚΟΣ(χρώματα), sqrt(9)')
    code = py(body.replace(' ΣΤΟ χρώματα', ''), head=head)
    # The Python is plain Python: the Greek names come back through the dictionary.
    assert 'import random\n' in code
    assert 'from math import sqrt' in code
    assert 'from random import shuffle\n' in code
    assert 'χ = random.choice(χρώματα)' in code
    assert 'shuffle(χρώματα)' in code and 'random.seed(1)' in code
    assert out("ΤΥΧΑΙΟ.seed(1)\nχ <- ΤΥΧΑΙΟ.ΕΠΙΛΟΓΗ(['α'])\nΓΡΑΨΕ χ", head='ΧΡΗΣΗ ΤΥΧΑΙΟ\n') == 'α\n'


# ---- ΣΤΟ as "is in" ----

def test_sto_is_in():
    body = ("λ <- [1, 2, 3]\nδ <- {'α': 1}\n"
            "ΓΡΑΨΕ 2 ΣΤΟ λ, 5 ΣΤΟ λ, 'α' ΣΤΟ δ, 'ησ' ΣΤΟ 'Θησέας', ΟΧΙ 5 ΣΤΟ λ\n"
            "ΑΝ 3 ΣΤΟ λ ΚΑΙ ΟΧΙ 'β' ΣΤΟ δ ΤΟΤΕ\n ΓΡΑΨΕ 'ναι'\nΤΕΛΟΣ_ΑΝ")
    assert out(body) == 'True False True True True\nναι\n'   # ΓΛΩΣΣΑ++ prints as Python
    code = py(body)
    assert "print(2 in λ" in code and "5 not in λ" in code and "3 in λ and 'β' not in δ" in code


def test_sto_round_trips():
    from glossapp import from_python
    src = "λ = [1, 2]\nif 2 in λ and 3 not in λ:\n    print('ναι')\n"
    g = from_python(src)
    assert 'ΑΝ 2 ΣΤΟ λ ΚΑΙ ΟΧΙ 3 ΣΤΟ λ ΤΟΤΕ' in g
    import ast
    assert ast.dump(ast.parse(to_python(g, plus=True))) == ast.dump(ast.parse(src))


@pytest.mark.parametrize('body, words', [
    ('λ <- 5\nΓΡΑΨΕ 1 ΣΤΟ λ', 'το ΣΤΟ ψάχνει μέσα σε λίστα, κείμενο ή λεξικό'),
    ("ΓΡΑΨΕ 1 ΣΤΟ 'κείμενο'", 'μέσα σε κείμενο το ΣΤΟ ψάχνει κείμενο'),
])
def test_sto_mistakes(body, words):
    with pytest.raises(GlossaError) as e:
        to_python(plus(body), plus=True)
    assert words in e.value.message


# ---- the five additions of Nov 30, 2026 ----

def test_joining_texts():
    assert out("όνομα <- 'Άννα'\nΓΡΑΨΕ 'Γεια ' + όνομα + '!'") == 'Γεια Άννα!\n'


def test_part_of_a_list_includes_both_ends():
    body = "λ <- ['α', 'β', 'γ', 'δ', 'ε']\nό <- 'Θησέας'\nΓΡΑΨΕ λ[1..3], λ[..1], λ[3..], ό[0..2]"
    assert out(body) == "['β', 'γ', 'δ'] ['α', 'β'] ['δ', 'ε'] Θησ\n"
    assert 'λ[1:4], λ[:2], λ[3:]' in py(body)


def test_tipota_is_none():
    assert out('χ <- ΤΙΠΟΤΑ\nΑΝ χ = ΤΙΠΟΤΑ ΤΟΤΕ\n ΓΡΑΨΕ "κενό"\nΤΕΛΟΣ_ΑΝ') == 'κενό\n'
    assert 'χ = None' in py('χ <- ΤΙΠΟΤΑ')


def test_for_each_with_two_names():
    body = "δ <- {'Άννα': 18, 'Νίκος': 15}\nΓΙΑ_ΚΑΘΕ όνομα, βαθμός ΣΤΟ δ.ΖΕΥΓΗ()\n ΓΡΑΨΕ όνομα, βαθμός\nΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ"
    assert out(body) == 'Άννα 18\nΝίκος 15\n'
    assert 'for όνομα, βαθμός in δ.items():' in py(body)


def test_function_as_a_value():
    subs = 'ΣΥΝΑΡΤΗΣΗ Γράμματα(λέξη)\nΑΡΧΗ\n ΕΠΙΣΤΡΕΨΕ ΜΗΚΟΣ(λέξη)\nΤΕΛΟΣ_ΣΥΝΑΡΤΗΣΗΣ\n'
    body = "ΓΡΑΨΕ ΤΑΞΙΝΟΜΗΜΕΝΗ(['ααα', 'α', 'αα'], key = Γράμματα)"
    assert out(body, subs=subs) == "['α', 'αα', 'ααα']\n"


def test_own_function_hides_the_command_of_the_same_name():
    # Case and accents never matter in names, so a student's Μέγιστο is the
    # name of the command ΜΕΓΙΣΤΟ (max). The student's own function wins, as in
    # Python, so plain ΓΛΩΣΣΑ programs with a function Μέγιστο still run.
    subs = 'ΣΥΝΑΡΤΗΣΗ Μέγιστο(α, β)\nΑΡΧΗ\n ΕΠΙΣΤΡΕΨΕ α + β\nΤΕΛΟΣ_ΣΥΝΑΡΤΗΣΗΣ\n'
    assert out('ΓΡΑΨΕ ΜΕΓΙΣΤΟ(3, 8)', subs=subs) == '11\n'


@pytest.mark.parametrize('body, decls, words', [
    ("ΓΡΑΨΕ Α[1..2]", 'ΜΕΤΑΒΛΗΤΕΣ\n ΑΚΕΡΑΙΕΣ: Α[3]\n', 'όχι από τον πίνακα Α'),
    ("λ <- [1]\nΓΡΑΨΕ λ['α'..2]", '', 'τα άκρα ενός τμήματος'),
])
def test_part_mistakes(body, decls, words):
    with pytest.raises(GlossaError) as e:
        to_python(plus(body, decls=decls), plus=True)
    assert words in e.value.message


def test_plain_glossa_still_refuses_joining_texts():
    with pytest.raises(GlossaError):
        to_python(prog_plain("ΓΡΑΨΕ 'α' + 'β'"))


def prog_plain(body):
    return f'ΠΡΟΓΡΑΜΜΑ Τ\nΑΡΧΗ\n{body}\nΤΕΛΟΣ_ΠΡΟΓΡΑΜΜΑΤΟΣ\n'


def test_value_from_a_function_written_further_down():
    # Reported by the AI course session: this used to crash with KeyError.
    subs = 'ΣΥΝΑΡΤΗΣΗ Φ(α)\nΑΡΧΗ\n ΕΠΙΣΤΡΕΨΕ α + 1\nΤΕΛΟΣ_ΣΥΝΑΡΤΗΣΗΣ\n'
    assert out('χ <- Φ(2)\nΓΡΑΨΕ χ', subs=subs) == '3\n'
    subs2 = ('ΣΥΝΑΡΤΗΣΗ Α(κ)\nΑΡΧΗ\n μ <- Β(κ)\n ΕΠΙΣΤΡΕΨΕ μ * 2\nΤΕΛΟΣ_ΣΥΝΑΡΤΗΣΗΣ\n'
             'ΣΥΝΑΡΤΗΣΗ Β(κ)\nΑΡΧΗ\n ΕΠΙΣΤΡΕΨΕ κ + 1\nΤΕΛΟΣ_ΣΥΝΑΡΤΗΣΗΣ\n')
    assert out('ΓΡΑΨΕ Α(4)', subs=subs2) == '10\n'


def test_builtins_accept_values_with_no_declared_type():
    # Reported by the AI course session.
    body = 'σ <- 0\nΓΙΑ_ΚΑΘΕ χ ΣΤΟ [3, 4]\n σ <- σ + χ ^ 2\nΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ\nΓΡΑΨΕ Τ_Ρ(σ), Α_Μ(σ / 2), Α_Τ(-σ)'
    assert out(body) == '5.0 12 25\n'


def test_variable_names_in_english_in_python_and_back():
    from glossapp.from_python import from_python
    src = 'ΧΡΗΣΗ ΤΥΧΑΙΟ\nμοντέλο <- [1, 2]\nΓΡΑΨΕ ΜΗΚΟΣ(μοντέλο)\n'
    code = to_python(src, plus=True)
    assert 'model = [1, 2]' in code and 'print(len(model))' in code
    assert 'μοντέλο <- [1, 2]' in from_python(code)


def test_no_english_name_when_the_program_uses_it_already():
    code = to_python('μοντέλο <- 1\nmodel <- 2\nΓΡΑΨΕ μοντέλο, model\n', plus=True)
    assert 'μοντέλο = 1' in code and 'model = 2' in code


def test_a_function_keeps_its_name_in_python():
    subs = 'ΣΥΝΑΡΤΗΣΗ Σφάλμα(α)\nΑΡΧΗ\n ΕΠΙΣΤΡΕΨΕ α * 2\nΤΕΛΟΣ_ΣΥΝΑΡΤΗΣΗΣ\n'
    code = py('ΓΡΑΨΕ ΣΦΑΛΜΑ(2)', subs=subs)
    assert 'def Σφάλμα(α)' in code and 'error' not in code


def test_our_names_in_any_case_and_accents():
    """Library names are ours, written ΤΥΧΑΙΟ, ΣΧΗΜΑ; the student may type them any way."""
    assert out("τυχαίο.seed(1)\nχ <- Τυχαιο.ΕΠΙΛΟΓΗ(['α'])\nΓΡΑΨΕ χ", head='ΧΡΗΣΗ τυχαίο\n') == 'α\n'
