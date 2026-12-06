"""Small runtime used by the Python that glossapp writes.

DIV and MOD follow ΓΛΩΣΣΑ (the quotient is cut toward zero, as in Pascal);
Python's // and % round down instead. For positive numbers they agree.
"""

__all__ = ['div', 'mod', 'πίνακας', 'λογική', 'διάβασε', 'μορφή', 'βήμα_ΓΙΑ', 'Πίνακας']


def div(a, b):
    """ΓΛΩΣΣΑ DIV: integer quotient cut toward zero (-7 DIV 2 = -3)."""
    if b == 0:
        raise ZeroDivisionError('DIV με το μηδέν')
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b > 0) else -q


def mod(a, b):
    """ΓΛΩΣΣΑ MOD: remainder with the sign of a (-7 MOD 2 = -1)."""
    if b == 0:
        raise ZeroDivisionError('MOD με το μηδέν')
    return a - b * div(a, b)


class ΣφάλμαΔείκτη(IndexError):
    pass


class Πίνακας(list):
    """A list that refuses indices outside its bounds, negative ones included.

    `βάση` is the first index of the ΓΛΩΣΣΑ program (1 by default); it is used
    only to write the message in the program's own numbering."""

    def __init__(self, items, βάση=1):
        super().__init__(items)
        self.βάση = βάση

    def _check(self, i):
        if isinstance(i, slice):
            return
        if not isinstance(i, int) or isinstance(i, bool):
            raise TypeError('ο δείκτης πίνακα πρέπει να είναι ακέραιος')
        if not 0 <= i < len(self):
            raise ΣφάλμαΔείκτη(f'ο δείκτης {i + self.βάση} είναι έξω από τα όρια του πίνακα '
                               f'({self.βάση} έως {len(self) - 1 + self.βάση})')

    def __getitem__(self, i):
        self._check(i)
        return super().__getitem__(i)

    def __setitem__(self, i, value):
        self._check(i)
        super().__setitem__(i, value)


def πίνακας(*sizes, βάση=1):
    """An array of the given sizes, every element without a value (None)."""
    if len(sizes) == 1:
        return Πίνακας([None] * sizes[0], βάση)
    return Πίνακας([πίνακας(*sizes[1:], βάση=βάση) for _ in range(sizes[0])], βάση)


def λογική(text):
    """Read a ΛΟΓΙΚΗ value typed as ΑΛΗΘΗΣ or ΨΕΥΔΗΣ."""
    word = text.strip().upper()
    if word in ('ΑΛΗΘΗΣ', 'ΑΛΗΘΉΣ', 'TRUE'):
        return True
    if word in ('ΨΕΥΔΗΣ', 'ΨΕΥΔΉΣ', 'FALSE'):
        return False
    raise ValueError(f'περίμενα ΑΛΗΘΗΣ ή ΨΕΥΔΗΣ και δόθηκε {text!r}')


def διάβασε():
    """ΓΛΩΣΣΑ++: read a line into a variable with no declared type.

    Whole numbers become int, other numbers float, anything else stays text."""
    text = input()
    for convert in (int, float):
        try:
            return convert(text)
        except ValueError:
            pass
    return text


def μορφή(x, δεκαδικά=2):
    """How ΓΡΑΨΕ shows a real or a logical value.

    Logical values as ΑΛΗΘΗΣ / ΨΕΥΔΗΣ. Reals with a fixed number of decimals, 2 by
    default, as Ο Διερμηνευτής της ΓΛΩΣΣΑΣ (its manual: Τ_Ρ(9) is shown as 3.00):
    0.33, 2.00, 2.50. It is called only for items of type real or logical, so an
    integer here is a real variable holding a whole number (0 → 0.00). Anything else
    is shown as Python shows it."""
    if isinstance(x, bool):
        return 'ΑΛΗΘΗΣ' if x else 'ΨΕΥΔΗΣ'
    if isinstance(x, int):
        x = float(x)
    if isinstance(x, float) and x == x and x not in (float('inf'), float('-inf')):
        return f'{x:.{δεκαδικά}f}'
    return x


def βήμα_ΓΙΑ(step):
    """The step of a ΓΙΑ held in a variable: a step of 0 would never end."""
    if step == 0:
        raise ValueError('το βήμα της ΓΙΑ είναι 0')
    return step
