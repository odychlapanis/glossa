"""ΓΛΩΣΣΑ in Jupyter and Google Colab.

    !pip install glossapp
    import glossapp

After the import every cell is ΓΛΩΣΣΑ of the book, and only ΓΛΩΣΣΑ: Python gives a
Greek syntax error, as in Ο Διερμηνευτής της ΓΛΩΣΣΑΣ. The one exception is the set-up
cell itself (pip, import glossapp), so that "run all" works.

`%glossa ΓΛΩΣΣΑ++` switches the notebook to ΓΛΩΣΣΑ++, where ΓΛΩΣΣΑ++ and Python cells
mix: a cell is ΓΛΩΣΣΑ++ when it is not valid Python and it looks like ΓΛΩΣΣΑ (a line
starts with ΠΡΟΓΡΑΜΜΑ, ΓΡΑΨΕ, ΧΡΗΣΗ, ..., or it uses <-), so `ΑΝ = 2` stays Python. `%glossa ΒΙΒΛΙΟ` goes
back. `%%glossa` forces one cell, `%glossa PYTHON` shows the Python of the last cell.
`%load_ext glossapp` does the same as the import.

Cells run in the notebook's own namespace: what a ΓΛΩΣΣΑ++ cell defines, the next
Python cell can use. Errors are shown in Greek with the line of the cell.
"""

import sys

from .errors import GlossaError
from .lexer import KEYWORDS, PLUS_KEYWORDS, canonical
from .run import FILENAME, glossa_line, greek_message
from .errors import RuntimeGlossaError
from .to_python import translate

MODES = {'ΒΙΒΛΙΟ': False, 'ΓΛΩΣΣΑ++': True}
FIRST_WORDS = KEYWORDS | PLUS_KEYWORDS


class Notebook:
    def __init__(self, shell):
        self.shell = shell
        self.plus = False
        self.last_python = None

    # ---- which cells are ΓΛΩΣΣΑ ----

    @staticmethod
    def first_word(source):
        for line in source.splitlines():
            text = line.strip()
            if not text or text.startswith('!'):
                continue
            word = ''
            for c in text:
                if c.isalnum() or c == '_':
                    word += c
                else:
                    break
            return word
        return ''

    @classmethod
    def looks_like_glossa(cls, source):
        """Some line starts with a word of ΓΛΩΣΣΑ, or the cell uses <- or ←."""
        if '<-' in source or '←' in source:
            return True
        return any(canonical(cls.first_word(line)) in FIRST_WORDS
                   for line in source.splitlines() if line.strip())

    @staticmethod
    def is_setup(source):
        """The set-up cell: only pip, shell and magic lines and the import of glossapp."""
        for line in source.splitlines():
            text = line.strip()
            if text and not (text[0] in '!%#' or text == 'import glossapp'
                             or text.startswith('from glossapp ')):
                return False
        return True

    def is_glossa(self, source):
        """ΒΙΒΛΙΟ: every cell but the set-up cell and magics. ΓΛΩΣΣΑ++: a cell whose
        first word is a word of ΓΛΩΣΣΑ and which is not valid Python."""
        if source.lstrip().startswith('%') or self.is_setup(source):
            return False
        if not self.plus:
            return True
        if not self.looks_like_glossa(source):
            return False
        try:
            compile(source, '<cell>', 'exec')
        except SyntaxError:
            return True
        return False

    def transform(self, lines):
        """IPython input transformer: a ΓΛΩΣΣΑ cell becomes a call that runs it."""
        source = ''.join(lines)
        if not self.is_glossa(source):
            return lines
        return [f'__import__("glossapp.notebook").notebook.run_cell({source!r})\n']

    # ---- running ----

    def run(self, source):
        python_source, linemap = translate(source, self.plus)
        self.last_python = python_source
        code = compile(python_source, FILENAME, 'exec')
        ns = self.shell.user_ns
        ns.setdefault('__name__', '__main__')
        try:
            exec(code, ns)
        except GlossaError:
            raise
        except Exception as exc:  # noqa: BLE001 - every error becomes a Greek message
            raise RuntimeGlossaError(greek_message(exc), glossa_line(exc, linemap)) from None

    # ---- %glossa and %%glossa ----

    def magic(self, line, cell=None):
        if cell is not None:
            self.run(cell)
            return
        word = canonical(line.strip())
        if word in MODES:
            self.plus = MODES[word]
            print('Τα κελιά ΓΛΩΣΣΑΣ τρέχουν ως', 'ΓΛΩΣΣΑ++' if self.plus else 'ΓΛΩΣΣΑ του βιβλίου')
        elif word == 'PYTHON':
            print(self.last_python or 'Δεν έχει τρέξει ακόμα κελί ΓΛΩΣΣΑΣ.')
        elif not word:
            print('Τα κελιά ΓΛΩΣΣΑΣ τρέχουν ως', 'ΓΛΩΣΣΑ++' if self.plus else 'ΓΛΩΣΣΑ του βιβλίου')
        else:
            print('Γράψτε %glossa ΒΙΒΛΙΟ, %glossa ΓΛΩΣΣΑ++ ή %glossa PYTHON', file=sys.stderr)


def show_error(shell, etype, value, tb, tb_offset=None):
    """A ΓΛΩΣΣΑ error: only its Greek message, without a Python traceback."""
    print(f'{value.kind}: {value}', file=sys.stderr)


_notebook = None


def run_cell(source):
    _notebook.run(source)


def load(shell):
    global _notebook
    if _notebook is not None and _notebook.shell is shell:
        return
    _notebook = Notebook(shell)
    shell.input_transformers_cleanup.append(_notebook.transform)
    shell.register_magic_function(_notebook.magic, 'line_cell', 'glossa')
    shell.set_custom_exc((GlossaError,), show_error)


def load_in_notebook():
    """Called by `import glossapp`: load only inside IPython (Jupyter, Colab)."""
    ipython = sys.modules.get('IPython')
    if ipython is None:
        return
    shell = ipython.get_ipython()
    if shell is not None:
        load(shell)
