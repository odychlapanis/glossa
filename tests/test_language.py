"""Semantics of plain ΓΛΩΣΣΑ, checked by running small programs."""

import pytest

from glossapp import run_with_input, to_python
from glossapp.errors import GlossaError, RuntimeGlossaError


def prog(body, decls='ΑΚΕΡΑΙΕΣ: ι, κ, ν\n  ΠΡΑΓΜΑΤΙΚΕΣ: χ\n  ΧΑΡΑΚΤΗΡΕΣ: σ\n  ΛΟΓΙΚΕΣ: λ',
         subs=''):
    return f'ΠΡΟΓΡΑΜΜΑ Τεστ\nΜΕΤΑΒΛΗΤΕΣ\n  {decls}\nΑΡΧΗ\n{body}\nΤΕΛΟΣ_ΠΡΟΓΡΑΜΜΑΤΟΣ\n{subs}'


def out(body, inp='', **kw):
    return run_with_input(prog(body, **kw), inp)


def test_write_adds_a_space_only_between_two_numbers():
    # As Ο Διερμηνευτής της ΓΛΩΣΣΑΣ: the book puts its own spaces inside the texts.
    assert out("ΓΡΑΨΕ 'α', 1, 2.5") == 'α1 2.50\n'
    assert out("ΓΡΑΨΕ 'α ', 1, ' β'") == 'α 1 β\n'


def test_empty_write_is_a_blank_line():
    assert out('ΓΡΑΨΕ') == '\n'


def test_read_typed_values():
    assert out("ΔΙΑΒΑΣΕ ι, χ, σ\nΓΡΑΨΕ ι + 1, χ * 2, σ", '4\n1.5\nΚώστας\n') == '5 3.00Κώστας\n'


@pytest.mark.parametrize('expr, expected', [
    ('7 DIV 2', '3'), ('7 MOD 2', '1'),
    ('-7 DIV 2', '-3'), ('-7 MOD 2', '-1'), ('7 DIV -2', '-3'), ('7 MOD -2', '1'),
    ('2 + 3 * 4', '14'), ('(2 + 3) * 4', '20'),
    ('2 ^ 3 ^ 2', '64'),            # same precedence, left to right
    ('-2 ^ 2', '-4'),
    ('2 ^ -1', '0.5'),
    ('7 / 2', '3.50'), ('8 / 2', '4.00'),
    ('Α_Μ(3.7)', '3'), ('Α_Τ(-4)', '4'), ('Τ_Ρ(16)', '4.00'),
    ('10 - 2 - 3', '5'), ('24 / 4 / 2', '3.00'), ('100 DIV 10 DIV 5', '2'),
])
def test_arithmetic(expr, expected):
    assert out(f'ΓΡΑΨΕ {expr}') == expected + '\n'


@pytest.mark.parametrize('cond, expected', [
    ("'κακός' < 'καλός'", 'ΑΛΗΘΗΣ'),
    ('3 > 2 ΚΑΙ 2 > 1', 'ΑΛΗΘΗΣ'),
    ('ΟΧΙ 3 > 2 Ή 1 = 1', 'ΑΛΗΘΗΣ'),    # ΟΧΙ binds tighter than Ή
    ('ΟΧΙ (3 > 2 Ή 1 = 1)', 'ΨΕΥΔΗΣ'),
    ('ΨΕΥΔΗΣ ΚΑΙ ΑΛΗΘΗΣ Ή ΑΛΗΘΗΣ', 'ΑΛΗΘΗΣ'),  # ΚΑΙ before Ή
    ('2 + 3 > 4', 'ΑΛΗΘΗΣ'),
    ('(1 < 2) = ΑΛΗΘΗΣ', 'ΑΛΗΘΗΣ'),
])
def test_logic(cond, expected):
    assert out(f'λ <- {cond}\nΓΡΑΨΕ λ') == expected + '\n'


def test_keywords_ignore_case_and_accents():
    src = 'πρόγραμμα α\nμεταβλητές\nακέραιες: ι\nαρχή\nγια ι από 1 μέχρι 2\nγράψε ι\nτέλος_επανάληψης\nτέλος_προγράμματος'
    assert run_with_input(src) == '1\n2\n'


def test_if_elif_else():
    body = ('ΓΙΑ ι ΑΠΟ 1 ΜΕΧΡΙ 3\n'
            ' ΑΝ ι = 1 ΤΟΤΕ\n  ΓΡΑΨΕ "ένα"\n ΑΛΛΙΩΣ_ΑΝ ι = 2 ΤΟΤΕ\n  ΓΡΑΨΕ "δύο"\n'
            ' ΑΛΛΙΩΣ\n  ΓΡΑΨΕ "άλλο"\n ΤΕΛΟΣ_ΑΝ\nΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ')
    assert out(body) == 'ένα\nδύο\nάλλο\n'


def test_for_variable_after_loop_is_one_past_the_end():
    assert out('ΓΙΑ ι ΑΠΟ 1 ΜΕΧΡΙ 10\nΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ\nΓΡΑΨΕ ι') == '11\n'


def test_for_that_never_runs_still_sets_the_variable():
    assert out('ι <- 99\nΓΙΑ ι ΑΠΟ 5 ΜΕΧΡΙ 1\n ΓΡΑΨΕ "όχι"\nΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ\nΓΡΑΨΕ ι') == '5\n'


def test_for_negative_and_real_steps():
    assert out('ΓΙΑ ι ΑΠΟ 5 ΜΕΧΡΙ 1 ΜΕ_ΒΗΜΑ -2\n ΓΡΑΨΕ ι\nΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ') == '5\n3\n1\n'
    assert out('ΓΙΑ χ ΑΠΟ 0 ΜΕΧΡΙ 1 ΜΕ_ΒΗΜΑ 0.5\n ΓΡΑΨΕ χ\nΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ') == '0.00\n0.50\n1.00\n'


def test_for_step_from_a_variable():
    assert out('ν <- -1\nΓΙΑ ι ΑΠΟ 2 ΜΕΧΡΙ 0 ΜΕ_ΒΗΜΑ ν\n ΓΡΑΨΕ ι\nΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ') == '2\n1\n0\n'


def test_for_end_is_computed_once():
    body = 'ν <- 3\nΓΙΑ ι ΑΠΟ 1 ΜΕΧΡΙ ν\n ν <- 10\n ΓΡΑΨΕ ι\nΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ'
    assert out(body) == '1\n2\n3\n'


def test_while_and_repeat_until():
    assert out('ι <- 0\nΟΣΟ ι < 3 ΕΠΑΝΑΛΑΒΕ\n ι <- ι + 1\nΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ\nΓΡΑΨΕ ι') == '3\n'
    assert out('ι <- 10\nΑΡΧΗ_ΕΠΑΝΑΛΗΨΗΣ\n ι <- ι + 1\nΜΕΧΡΙΣ_ΟΤΟΥ ι > 5\nΓΡΑΨΕ ι') == '11\n'


def test_select_values_ranges_and_comparisons():
    body = ('ΓΙΑ ι ΑΠΟ 1 ΜΕΧΡΙ 6\n ΕΠΙΛΕΞΕ ι * 2\n  ΠΕΡΙΠΤΩΣΗ 2, 4\n   ΓΡΑΨΕ "α"\n'
            '  ΠΕΡΙΠΤΩΣΗ 6..8\n   ΓΡΑΨΕ "β"\n  ΠΕΡΙΠΤΩΣΗ >= 12\n   ΓΡΑΨΕ "γ"\n'
            '  ΠΕΡΙΠΤΩΣΗ ΑΛΛΙΩΣ\n   ΓΡΑΨΕ "δ"\n ΤΕΛΟΣ_ΕΠΙΛΟΓΩΝ\nΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ')
    assert out(body) == 'α\nα\nβ\nβ\nδ\nγ\n'


def test_arrays_one_and_two_dimensional():
    body = ('ΓΙΑ ι ΑΠΟ 1 ΜΕΧΡΙ 2\n ΓΙΑ κ ΑΠΟ 1 ΜΕΧΡΙ 3\n  Β[ι, κ] <- 10 * ι + κ\n'
            ' ΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ\nΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ\nΓΡΑΨΕ Β[1, 1], Β[2, 3]\nΑ[3] <- 7\nΓΡΑΨΕ Α[3]')
    assert out(body, decls='ΑΚΕΡΑΙΕΣ: ι, κ, Α[3], Β[2, 3]') == '11 23\n7\n'


def test_procedure_copies_values_in_and_out():
    subs = ('ΔΙΑΔΙΚΑΣΙΑ Αύξησε(α, β)\nΜΕΤΑΒΛΗΤΕΣ\n ΑΚΕΡΑΙΕΣ: α, β\nΑΡΧΗ\n'
            ' α <- α + 1\n β <- α * 10\nΤΕΛΟΣ_ΔΙΑΔΙΚΑΣΙΑΣ\n')
    assert out('ι <- 1\nΚΑΛΕΣΕ Αύξησε(ι, κ)\nΓΡΑΨΕ ι, κ', subs=subs) == '2 20\n'


def test_procedure_changes_array():
    subs = ('ΔΙΑΔΙΚΑΣΙΑ Γέμισε(Π)\nΜΕΤΑΒΛΗΤΕΣ\n ΑΚΕΡΑΙΕΣ: Π[3], ι\nΑΡΧΗ\n'
            ' ΓΙΑ ι ΑΠΟ 1 ΜΕΧΡΙ 3\n  Π[ι] <- ι * ι\n ΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ\nΤΕΛΟΣ_ΔΙΑΔΙΚΑΣΙΑΣ\n')
    assert out('ΚΑΛΕΣΕ Γέμισε(Α)\nΓΡΑΨΕ Α[1], Α[2], Α[3]', decls='ΑΚΕΡΑΙΕΣ: Α[3]', subs=subs) == '1 4 9\n'


def test_procedure_without_parameters():
    subs = 'ΔΙΑΔΙΚΑΣΙΑ Χαιρέτα\nΑΡΧΗ\n ΓΡΑΨΕ "γεια"\nΤΕΛΟΣ_ΔΙΑΔΙΚΑΣΙΑΣ\n'
    assert out('ΚΑΛΕΣΕ Χαιρέτα', subs=subs) == 'γεια\n'


def test_recursive_function():
    subs = ('ΣΥΝΑΡΤΗΣΗ Παρ(ν): ΑΚΕΡΑΙΑ\nΜΕΤΑΒΛΗΤΕΣ\n ΑΚΕΡΑΙΕΣ: ν\nΑΡΧΗ\n'
            ' ΑΝ ν = 0 ΤΟΤΕ\n  Παρ <- 1\n ΑΛΛΙΩΣ\n  Παρ <- ν * Παρ(ν - 1)\n ΤΕΛΟΣ_ΑΝ\n'
            'ΤΕΛΟΣ_ΣΥΝΑΡΤΗΣΗΣ\n')
    assert out('ΓΡΑΨΕ Παρ(5)', subs=subs) == '120\n'


def test_function_assigning_its_name_more_than_once():
    subs = ('ΣΥΝΑΡΤΗΣΗ Μέγιστο(α, β): ΑΚΕΡΑΙΑ\nΜΕΤΑΒΛΗΤΕΣ\n ΑΚΕΡΑΙΕΣ: α, β\nΑΡΧΗ\n'
            ' Μέγιστο <- α\n ΑΝ β > α ΤΟΤΕ\n  Μέγιστο <- β\n ΤΕΛΟΣ_ΑΝ\nΤΕΛΟΣ_ΣΥΝΑΡΤΗΣΗΣ\n')
    assert out('ΓΡΑΨΕ Μέγιστο(3, 8), Μέγιστο(9, 2)', subs=subs) == '8 9\n'


def test_constants_and_continuation_lines():
    src = ('ΠΡΟΓΡΑΜΜΑ Κ\nΣΤΑΘΕΡΕΣ\n ΦΠΑ = 0.24\n Ν = 2\nΜΕΤΑΒΛΗΤΕΣ\n ΑΚΕΡΑΙΕΣ: Α[Ν],\n  ι\nΑΡΧΗ\n'
           'ΓΡΑΨΕ "ΦΠΑ:",\n& ΦΠΑ * 100\nΤΕΛΟΣ_ΠΡΟΓΡΑΜΜΑΤΟΣ Κ\n')
    assert run_with_input(src) == 'ΦΠΑ:24.00\n'


def test_names_that_are_python_words():
    src = 'ΠΡΟΓΡΑΜΜΑ print\nΜΕΤΑΒΛΗΤΕΣ\n ΑΚΕΡΑΙΕΣ: input, range, if\nΑΡΧΗ\n input <- 2\n if <- input\n ΓΡΑΨΕ if\nΤΕΛΟΣ_ΠΡΟΓΡΑΜΜΑΤΟΣ'
    assert run_with_input(src) == '2\n'


# ---- the Python it writes ----

def test_python_is_plain():
    py = to_python(prog('ΓΙΑ ι ΑΠΟ 1 ΜΕΧΡΙ 10\n ΓΡΑΨΕ ι\nΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ'))
    assert 'for ι in range(1, 11):' in py
    assert 'print(ι)' in py


def test_comments_are_kept():
    py = to_python(prog('! αρχή\nι <- 1  ! ένα\nΓΡΑΨΕ ι'))
    assert '# αρχή' in py and 'ι = 1  # ένα' in py


def test_procedure_becomes_function_returning_outputs():
    subs = ('ΔΙΑΔΙΚΑΣΙΑ Πράξεις(Χ, Υ, Δ, Σ)\nΜΕΤΑΒΛΗΤΕΣ\n ΑΚΕΡΑΙΕΣ: Χ, Υ, Δ, Σ\nΑΡΧΗ\n'
            ' Δ <- Χ - Υ\n Σ <- Χ + Υ\nΤΕΛΟΣ_ΔΙΑΔΙΚΑΣΙΑΣ\n')
    py = to_python(prog('ΚΑΛΕΣΕ Πράξεις(5, 3, ι, κ)', subs=subs))
    assert 'def Πράξεις(Χ: int, Υ: int):' in py
    assert 'return Δ, Σ' in py
    assert 'ι, κ = Πράξεις(5, 3)' in py


# ---- errors while running ----

@pytest.mark.parametrize('body, inp, line, words', [
    ('ι <- 0\nΓΡΑΨΕ 5 / ι', '', 6, 'διαίρεση με το μηδέν'),
    ('ι <- 0\nΓΡΑΨΕ 5 DIV ι', '', 6, 'διαίρεση με το μηδέν'),
    ('ΓΡΑΨΕ ι', '', 5, 'πριν πάρει τιμή'),
    ('ΔΙΑΒΑΣΕ ι', 'abc\n', 5, 'περίμενα ακέραιο'),
    ('ΔΙΑΒΑΣΕ ι', '', 5, 'δεδομένα εισόδου'),
    ('ι <- 0\nΑ[ι] <- 1', '', 6, 'ο δείκτης 0 είναι έξω από τα όρια του πίνακα (1 έως 3)'),
    ('ι <- 4\nΓΡΑΨΕ Α[ι]', '', 6, 'ο δείκτης 4'),
    ('ΓΡΑΨΕ Α[1] + 1', '', 5, 'στοιχείο πίνακα που δεν έχει πάρει τιμή'),
    ('ΓΡΑΨΕ Τ_Ρ(-1)', '', 5, 'ρίζα αρνητικού'),
])
def test_runtime_errors(body, inp, line, words):
    with pytest.raises(RuntimeGlossaError) as e:
        out(body, inp, decls='ΑΚΕΡΑΙΕΣ: ι, Α[3]')
    assert e.value.line == line
    assert words in e.value.message


# ---- how typeset programs (books, exam answers) are written ----

def test_typeset_quotes_dashes_and_arrows():
    assert out("ι ← 5 – 3\nΓΡΑΨΕ ‘α’, ι, ‘ ‘, ´β´") == 'α2 β\n'


def test_string_continued_on_the_next_line():
    assert out("ΓΡΑΨΕ 'πάνω\n&από', 1") == 'πάνω από1\n'


def test_spaced_comparisons_double_curly_quotes_and_page_breaks():
    assert out('ι <- 1\nΑΝ ι < > 0 ΚΑΙ ι > = 1 ΚΑΙ ι < = 1 ΤΟΤΕ\n\x0c ΓΡΑΨΕ “ναι”, «α»\nΤΕΛΟΣ_ΑΝ') == 'ναια\n'


def test_two_strings_joined_by_a_continuation_line():
    assert out("ΓΡΑΨΕ 'πάνω'\n&'από', 1") == 'πάνω από1\n'


# ---- accents never matter; case does, in names ----

def test_accents_never_matter_in_names():
    src = 'ΠΡΟΓΡΑΜΜΑ Τ\nΜΕΤΑΒΛΗΤΕΣ\n ΑΚΕΡΑΙΕΣ: θέση, εις\nΑΡΧΗ\n θεση <- 2\n εισ <- θέση + 1\n ΓΡΑΨΕ θέση, εις\nΤΕΛΟΣ_ΠΡΟΓΡΑΜΜΑΤΟΣ'
    assert run_with_input(src) == '2 3\n'
    assert 'θέση = 2' in to_python(src)    # written as it was declared


def test_case_and_accents_do_not_matter_in_names():
    # As in the interpreters teachers use: Μ, μ, Θέση and ΘΕΣΗ name one variable each.
    assert out('Κ <- 1\nκ <- κ + 1\nΓΡΑΨΕ Κ', decls='ΑΚΕΡΑΙΕΣ: Κ') == '2\n'
    assert out('θέση <- 3\nΓΡΑΨΕ ΘΕΣΗ', decls='ΑΚΕΡΑΙΕΣ: Θεση') == '3\n'


def test_declaring_a_name_twice_in_another_case_is_an_error():
    with pytest.raises(GlossaError) as e:
        out('Μ <- 1', decls='ΑΚΕΡΑΙΕΣ: Μ, μ')
    assert 'η μεταβλητή μ έχει ήδη δηλωθεί ως Μ' in e.value.message


def test_a_parameter_keeps_its_own_spelling():
    src = ('ΠΡΟΓΡΑΜΜΑ Τ\nΜΕΤΑΒΛΗΤΕΣ\n ΑΚΕΡΑΙΕΣ: χ\nΑΡΧΗ\n χ <- Φ(2)\n ΓΡΑΨΕ χ\nΤΕΛΟΣ_ΠΡΟΓΡΑΜΜΑΤΟΣ\n'
           'ΣΥΝΑΡΤΗΣΗ φ(Χ): ΑΚΕΡΑΙΑ\nΜΕΤΑΒΛΗΤΕΣ\n ΑΚΕΡΑΙΕΣ: Χ\nΑΡΧΗ\n Φ <- Χ * 2\nΤΕΛΟΣ_ΣΥΝΑΡΤΗΣΗΣ\n')
    py = to_python(src)
    assert 'def Φ(Χ: int)' in py or 'def φ(Χ: int)' in py


# ---- decisions after step 7 (Nov 30, 2026) ----

@pytest.mark.parametrize('expr, expected', [
    # 2 decimals, as Ο Διερμηνευτής της ΓΛΩΣΣΑΣ (D8, Dec 6, 2026)
    ('0.1 + 0.2', '0.30'),                      # no float noise
    ('10.0 ^ 20', '100000000000000000000.00'),  # no exponent
    ('1 / 3', '0.33'),
    ('4 / 2', '2.00'),
    ('0.000001 * 1', '0.00'),
    ('-2.5', '-2.50'),
])
def test_reals_print_cleanly(expr, expected):
    assert out(f'ΓΡΑΨΕ {expr}') == expected + '\n'


def test_trigonometry_in_degrees():
    assert out('ΓΡΑΨΕ ΗΜ(30), ΣΥΝ(60), ΕΦ(45)') == '0.50 0.50 1.00\n'


def test_zero_step_in_a_variable_stops():
    with pytest.raises(RuntimeGlossaError) as e:
        out('ν <- 0\nΓΙΑ ι ΑΠΟ 1 ΜΕΧΡΙ 3 ΜΕ_ΒΗΜΑ ν\n ΓΡΑΨΕ ι\nΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ')
    assert 'το βήμα της ΓΙΑ είναι 0' in e.value.message
    assert e.value.line == 9   # the ΓΙΑ line


def test_minus_before_power_stays_minus_four():
    assert out('ΓΡΑΨΕ -2 ^ 2') == '-4\n'


def test_read_refuses_a_logical_variable():
    # As Ο Διερμηνευτής της ΓΛΩΣΣΑΣ: ΔΙΑΒΑΣΕ reads numbers and texts only.
    with pytest.raises(GlossaError) as e:
        to_python(prog('ΔΙΑΒΑΣΕ λ'))
    assert 'λογικές' in e.value.message


def test_reals_compare_rounded_to_8_decimals():
    # D7, as Ο Διερμηνευτής της ΓΛΩΣΣΑΣ: the book's reals have infinitely many digits.
    assert out('ΓΡΑΨΕ 0.1 + 0.2 = 0.3, 10 / 3 * 3 = 10') == 'ΑΛΗΘΗΣΑΛΗΘΗΣ\n'
    assert out('χ <- 0.1 + 0.2\nΑΝ χ >= 0.3 ΤΟΤΕ\n ΓΡΑΨΕ 1\nΤΕΛΟΣ_ΑΝ') == '1\n'
    assert out('ΓΙΑ χ ΑΠΟ 0 ΜΕΧΡΙ 0.3 ΜΕ_ΒΗΜΑ 0.1\n ΓΡΑΨΕ χ\nΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ') == \
        '0.00\n0.10\n0.20\n0.30\n'
    assert out('χ <- 0.1 + 0.2\nΕΠΙΛΕΞΕ χ\n ΠΕΡΙΠΤΩΣΗ 0.3\n  ΓΡΑΨΕ 1\n'
               ' ΠΕΡΙΠΤΩΣΗ ΑΛΛΙΩΣ\n  ΓΡΑΨΕ 2\nΤΕΛΟΣ_ΕΠΙΛΟΓΩΝ') == '1\n'
    assert out('ΓΡΑΨΕ 0.000000001 = 0, 0.00000001 = 0') == 'ΑΛΗΘΗΣΨΕΥΔΗΣ\n'


def test_glossa_plus_compares_reals_as_python():
    assert run_with_input('ΓΡΑΨΕ 0.1 + 0.2 = 0.3', plus=True) == 'False\n'
