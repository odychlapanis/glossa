"""Run a ΓΛΩΣΣΑ program: translate to Python, execute, report errors in Greek."""

import contextlib
import io
import re
import sys

from .errors import RuntimeGlossaError
from .runtime import ΣφάλμαΔείκτη
from .to_python import translate

FILENAME = '<ΓΛΩΣΣΑ>'


def greek_message(exc):
    """A plain Greek message for an exception raised by the generated Python."""
    text = str(exc)
    if isinstance(exc, ZeroDivisionError):
        return 'διαίρεση με το μηδέν'
    if isinstance(exc, ΣφάλμαΔείκτη):
        return text
    if isinstance(exc, UnboundLocalError) or isinstance(exc, NameError):
        m = re.search(r"'([^']+)'", text)
        name = m.group(1) if m else '?'
        return f'η {name} χρησιμοποιείται πριν πάρει τιμή'
    if isinstance(exc, EOFError):
        return 'το ΔΙΑΒΑΣΕ δεν βρήκε άλλα δεδομένα εισόδου'
    if isinstance(exc, ValueError):
        m = re.match(r"invalid literal for int\(\) with base 10: (.*)", text)
        if m:
            return f'περίμενα ακέραιο αριθμό και δόθηκε {m.group(1)}'
        m = re.match(r"could not convert string to float: (.*)", text)
        if m:
            return f'περίμενα αριθμό και δόθηκε {m.group(1)}'
        if text == 'math domain error':
            return 'μαθηματική πράξη εκτός ορίων (π.χ. ρίζα αρνητικού ή λογάριθμος του μηδενός)'
        return text
    if isinstance(exc, TypeError) and 'NoneType' in text:
        return 'χρησιμοποιείται στοιχείο πίνακα που δεν έχει πάρει τιμή'
    if isinstance(exc, RecursionError):
        return 'πάρα πολλές κλήσεις της ίδιας συνάρτησης (αναδρομή που δεν σταματά)'
    if isinstance(exc, OverflowError):
        return 'ο αριθμός έγινε πολύ μεγάλος'
    return f'{type(exc).__name__}: {text}'


def glossa_line(exc, linemap):
    line = None
    tb = exc.__traceback__
    while tb is not None:
        if tb.tb_frame.f_code.co_filename == FILENAME:
            line = linemap.get(tb.tb_lineno, line)
        tb = tb.tb_next
    return line


def execute(python_source, linemap):
    """Execute translated Python with the real stdin and stdout."""
    code = compile(python_source, FILENAME, 'exec')
    namespace = {'__name__': '__main__'}
    try:
        exec(code, namespace)
    except RecursionError as exc:
        raise RuntimeGlossaError(greek_message(exc), glossa_line(exc, linemap)) from None
    except Exception as exc:  # noqa: BLE001 - every error becomes a Greek message
        raise RuntimeGlossaError(greek_message(exc), glossa_line(exc, linemap)) from None


def run(source, plus=False):
    python_source, linemap = translate(source, plus)
    execute(python_source, linemap)


def run_with_input(source, input_text='', plus=False):
    """Run and return everything printed. Errors propagate as GlossaError."""
    python_source, linemap = translate(source, plus)
    out = io.StringIO()
    old_stdin = sys.stdin
    sys.stdin = io.StringIO(input_text)
    try:
        with contextlib.redirect_stdout(out):
            execute(python_source, linemap)
    finally:
        sys.stdin = old_stdin
    return out.getvalue()
