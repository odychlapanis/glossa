"""Lexer for ΓΛΩΣΣΑ.

Keywords are matched without regard to case or accents (ΑΡΧΗ, Αρχή and αρχη are
the same word), so `Ή` and `Η` are both the operator OR. Names are kept exactly
as written.
"""

import unicodedata
from dataclasses import dataclass

from .errors import SyntaxGlossaError

KEYWORDS = {
    'ΠΡΟΓΡΑΜΜΑ', 'ΤΕΛΟΣ_ΠΡΟΓΡΑΜΜΑΤΟΣ', 'ΣΤΑΘΕΡΕΣ', 'ΜΕΤΑΒΛΗΤΕΣ', 'ΑΡΧΗ',
    'ΑΚΕΡΑΙΕΣ', 'ΠΡΑΓΜΑΤΙΚΕΣ', 'ΧΑΡΑΚΤΗΡΕΣ', 'ΛΟΓΙΚΕΣ',
    'ΑΚΕΡΑΙΑ', 'ΠΡΑΓΜΑΤΙΚΗ', 'ΧΑΡΑΚΤΗΡΑΣ', 'ΛΟΓΙΚΗ',
    'ΓΡΑΨΕ', 'ΔΙΑΒΑΣΕ',
    'ΑΝ', 'ΤΟΤΕ', 'ΑΛΛΙΩΣ', 'ΑΛΛΙΩΣ_ΑΝ', 'ΤΕΛΟΣ_ΑΝ',
    'ΕΠΙΛΕΞΕ', 'ΠΕΡΙΠΤΩΣΗ', 'ΤΕΛΟΣ_ΕΠΙΛΟΓΩΝ',
    'ΟΣΟ', 'ΕΠΑΝΑΛΑΒΕ', 'ΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ', 'ΑΡΧΗ_ΕΠΑΝΑΛΗΨΗΣ', 'ΜΕΧΡΙΣ_ΟΤΟΥ',
    'ΓΙΑ', 'ΑΠΟ', 'ΜΕΧΡΙ', 'ΜΕ_ΒΗΜΑ',
    'ΣΥΝΑΡΤΗΣΗ', 'ΤΕΛΟΣ_ΣΥΝΑΡΤΗΣΗΣ', 'ΔΙΑΔΙΚΑΣΙΑ', 'ΤΕΛΟΣ_ΔΙΑΔΙΚΑΣΙΑΣ', 'ΚΑΛΕΣΕ',
    'ΚΑΙ', 'Η', 'ΟΧΙ', 'DIV', 'MOD', 'ΑΛΗΘΗΣ', 'ΨΕΥΔΗΣ',
}

# Keywords of ΓΛΩΣΣΑ++ only; in plain ΓΛΩΣΣΑ these are ordinary names.
PLUS_KEYWORDS = {'ΧΡΗΣΗ', 'ΩΣ', 'ΓΙΑ_ΚΑΘΕ', 'ΣΤΟ', 'ΔΙΑΚΟΠΗ', 'ΣΥΝΕΧΙΣΕ', 'ΕΠΙΣΤΡΕΨΕ',
                 'ΔΕΙΚΤΕΣ_ΑΠΟ', 'PDIV', 'PMOD', 'ΤΙΠΟΤΑ'}

# Two words that the book also writes with a space.
TWO_WORD = {('ΜΕ', 'ΒΗΜΑ'): 'ΜΕ_ΒΗΜΑ'}

OPERATORS = ['<-', '<=', '>=', '<>', '..', '←', '≤', '≥', '≠', '–', '−', '—',
             '=', '<', '>', '+', '-', '*', '/', '^', '(', ')', '[', ']', ',', ':',
             '.', '{', '}']
# Typeset programs (books, exam answers) use dashes for minus.
OP_ALIASES = {'←': '<-', '≤': '<=', '≥': '>=', '≠': '<>', '–': '-', '−': '-', '—': '-'}

# Single quotes as typeset: any of them closes a string opened by any other.
SINGLE_QUOTES = "'‘’´΄`"
DOUBLE_QUOTES = '"“”«»'



def canonical(word):
    """Upper case, no accents, final sigma folded: the form keywords are matched in."""
    decomposed = unicodedata.normalize('NFD', word)
    stripped = ''.join(c for c in decomposed if unicodedata.category(c) != 'Mn')
    return stripped.upper()


@dataclass
class Token:
    kind: str      # NAME, KEYWORD, NUMBER, STRING, OP, NEWLINE, EOF
    value: object  # canonical keyword, name as written, number, string, operator
    line: int
    col: int
    text: str = ''  # source text, for messages

    def __repr__(self):
        return f'{self.kind}({self.value!r})@{self.line}'

    def show(self):
        if self.kind == 'NEWLINE':
            return 'το τέλος της γραμμής'
        if self.kind == 'EOF':
            return 'το τέλος του προγράμματος'
        return self.text or str(self.value)


def is_letter(c):
    return c.isalpha() and unicodedata.category(c).startswith('L')


def tokenize(source, comments=None, plus=False):
    """Tokens of `source`. If `comments` is a list, (line, text, whole_line) is
    appended to it for every ! comment."""
    tokens = []
    lines = source.replace('\r\n', '\n').replace('\r', '\n').split('\n')
    k = 0
    while k < len(lines):
        line = lines[k]
        k += 1
        lineno = k
        i = 0
        n = len(line)
        stripped = line.lstrip()
        if stripped.startswith('&'):
            # Continuation of the previous line: drop the NEWLINE before it.
            if tokens and tokens[-1].kind == 'NEWLINE':
                tokens.pop()
            i = line.index('&') + 1
            continued = True
        else:
            continued = False
        line_tokens_start = len(tokens)
        while i < n:
            c = line[i]
            if c.isspace():  # page breaks (\f) and non-breaking spaces from PDFs too
                i += 1
                continue
            # The book's operator table prints < >, < = and > = with a space.
            if c in '<>' and i + 2 < n and line[i + 1] == ' ' and line[i + 2] in '=>' \
                    and (c, line[i + 2]) != ('>', '>'):
                tokens.append(Token('OP', c + line[i + 2], lineno, i + 1, line[i:i + 3]))
                i += 3
                continue
            if c == '!':
                if comments is not None:
                    comments.append((lineno, line[i + 1:].rstrip(), len(tokens) == line_tokens_start))
                break
            col = i + 1
            if c.isdigit():
                j = i
                while j < n and line[j].isdigit():
                    j += 1
                is_real = False
                if j + 1 < n and line[j] == '.' and line[j + 1].isdigit():
                    is_real = True
                    j += 1
                    while j < n and line[j].isdigit():
                        j += 1
                text = line[i:j]
                if j < n and is_letter(line[j]):
                    raise SyntaxGlossaError(
                        f'το όνομα δεν μπορεί να αρχίζει με ψηφίο: {line[i:].split()[0]}', lineno)
                tokens.append(Token('NUMBER', float(text) if is_real else int(text), lineno, col, text))
                i = j
                continue
            if is_letter(c):
                j = i
                while j < n and (is_letter(line[j]) or line[j].isdigit() or line[j] == '_'
                                 or unicodedata.category(line[j]) == 'Mn'):
                    j += 1
                word = line[i:j]
                canon = canonical(word)
                prev = tokens[-1] if len(tokens) > line_tokens_start else None
                if prev is not None and prev.kind == 'NAME' and (canonical(prev.value), canon) in TWO_WORD:
                    tokens[-1] = Token('KEYWORD', TWO_WORD[(canonical(prev.value), canon)],
                                       prev.line, prev.col, prev.text + ' ' + word)
                elif canon in KEYWORDS or (plus and canon in PLUS_KEYWORDS):
                    tokens.append(Token('KEYWORD', canon, lineno, col, word))
                else:
                    tokens.append(Token('NAME', word, lineno, col, word))
                i = j
                continue
            if c in SINGLE_QUOTES or c in DOUBLE_QUOTES:
                closers = SINGLE_QUOTES if c in SINGLE_QUOTES else DOUBLE_QUOTES
                j = i + 1
                while True:
                    while j < n and line[j] not in closers:
                        j += 1
                    if j < n:
                        break
                    # A string may go on in a continuation line that starts with &;
                    # the two parts are joined with one space.
                    if k < len(lines) and lines[k].lstrip().startswith('&'):
                        rest = lines[k].lstrip()[1:]
                        k += 1
                        line = line + ' ' + rest
                        n = len(line)
                        continue
                    raise SyntaxGlossaError('το κείμενο σε εισαγωγικά δεν κλείνει στην ίδια γραμμή', lineno)
                tokens.append(Token('STRING', line[i + 1:j], lineno, col, line[i:j + 1]))
                i = j + 1
                continue
            for op in OPERATORS:
                if line.startswith(op, i):
                    tokens.append(Token('OP', OP_ALIASES.get(op, op), lineno, col, op))
                    i += len(op)
                    break
            else:
                raise SyntaxGlossaError(f'άγνωστος χαρακτήρας «{c}»', lineno)
        # A message split into two strings across a & line is one string,
        # as exam answers print it: the parts are joined with one space.
        if (continued and line_tokens_start > 0 and len(tokens) > line_tokens_start
                and tokens[line_tokens_start - 1].kind == 'STRING'
                and tokens[line_tokens_start].kind == 'STRING'):
            a, b = tokens[line_tokens_start - 1], tokens.pop(line_tokens_start)
            a.value = a.value + ' ' + b.value
            a.text = a.text + ' ' + b.text
        if len(tokens) > line_tokens_start:
            last = tokens[-1]
            # A list that ends with a comma continues on the next line.
            if not (last.kind == 'OP' and last.value == ','):
                tokens.append(Token('NEWLINE', None, lineno, len(line) + 1))
    tokens.append(Token('EOF', None, len(lines), 1))
    unify_names(tokens)
    return tokens


def without_accents(word):
    """The name with accents removed and a final ς written as σ; case is kept."""
    decomposed = unicodedata.normalize('NFD', word)
    return ''.join(c for c in decomposed if unicodedata.category(c) != 'Mn').replace('ς', 'σ')


def unify_names(tokens):
    """Accents and case never matter in names: θέση, θεση and ΘΕΣΗ are one name,
    and so are εις and εισ, as in the interpreters teachers use (declaring both
    Μ and μ is «Το αναγνωριστικό «μ» έχει ξαναδηλωθεί»).

    Every spelling of a name is replaced by the one it first appears with, so
    the Python is consistent. Program and subprogram names are one spelling
    everywhere; every other name is unified within its own program or
    subprogram, so a parameter keeps the spelling its subprogram gives it.
    Names after a dot (library attributes) are left as written; the dictionary
    matches them without regard to accents or case."""
    units = {'ΠΡΟΓΡΑΜΜΑ', 'ΣΥΝΑΡΤΗΣΗ', 'ΔΙΑΔΙΚΑΣΙΑ', 'ΚΛΑΣΗ'}
    unit_names = {}
    for k, t in enumerate(tokens[:-1]):
        if t.kind == 'KEYWORD' and t.value in units and tokens[k + 1].kind == 'NAME':
            unit_names.setdefault(canonical(tokens[k + 1].value), tokens[k + 1].value)
    first = {}
    for k, t in enumerate(tokens):
        if t.kind == 'KEYWORD' and t.value in units:
            first = {}
            continue
        if t.kind != 'NAME':
            continue
        if k > 0 and tokens[k - 1].kind == 'OP' and tokens[k - 1].value == '.':
            continue
        key = canonical(t.value)
        t.value = unit_names[key] if key in unit_names else first.setdefault(key, t.value)
