"""Recursive descent parser for ΓΛΩΣΣΑ. Errors are plain Greek, with the line."""

import difflib

from . import ast as A
from .errors import SyntaxGlossaError
from .lexer import canonical, tokenize

STATEMENT_KEYWORDS = ['ΓΡΑΨΕ', 'ΔΙΑΒΑΣΕ', 'ΑΝ', 'ΕΠΙΛΕΞΕ', 'ΟΣΟ', 'ΑΡΧΗ_ΕΠΑΝΑΛΗΨΗΣ',
                      'ΓΙΑ', 'ΚΑΛΕΣΕ']
TYPE_SECTIONS = ['ΑΚΕΡΑΙΕΣ', 'ΠΡΑΓΜΑΤΙΚΕΣ', 'ΧΑΡΑΚΤΗΡΕΣ', 'ΛΟΓΙΚΕΣ']
RETURN_TYPES = {'ΑΚΕΡΑΙΑ': 'ΑΚΕΡΑΙΑ', 'ΠΡΑΓΜΑΤΙΚΗ': 'ΠΡΑΓΜΑΤΙΚΗ',
                'ΧΑΡΑΚΤΗΡΑΣ': 'ΧΑΡΑΚΤΗΡΑΣ', 'ΛΟΓΙΚΗ': 'ΛΟΓΙΚΗ',
                'ΑΚΕΡΑΙΕΣ': 'ΑΚΕΡΑΙΑ', 'ΠΡΑΓΜΑΤΙΚΕΣ': 'ΠΡΑΓΜΑΤΙΚΗ',
                'ΧΑΡΑΚΤΗΡΕΣ': 'ΧΑΡΑΚΤΗΡΑΣ', 'ΛΟΓΙΚΕΣ': 'ΛΟΓΙΚΗ'}
COMPARE = ['=', '<>', '<', '>', '<=', '>=']

# Common misspellings of keywords, and what was meant.
MISSPELLINGS = {
    'ΕΑΝ': 'ΑΝ', 'ΕΩΣ': 'ΜΕΧΡΙ', 'ΤΥΠΩΣΕ': 'ΓΡΑΨΕ', 'ΕΚΤΥΠΩΣΕ': 'ΓΡΑΨΕ', 'ΕΜΦΑΝΙΣΕ': 'ΓΡΑΨΕ',
    'ΑΛΛΙΩΣΑΝ': 'ΑΛΛΙΩΣ_ΑΝ', 'ΜΕΧΡΙΣΟΤΟΥ': 'ΜΕΧΡΙΣ_ΟΤΟΥ', 'ΜΕΧΡΙ_ΟΤΟΥ': 'ΜΕΧΡΙΣ_ΟΤΟΥ',
    'ΤΕΛΟΣΑΝ': 'ΤΕΛΟΣ_ΑΝ', 'ΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗ': 'ΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ', 'ΕΠΑΝΑΛΑΒΕΙ': 'ΕΠΑΝΑΛΑΒΕ',
    'ΔΙΑΒΑΖΕ': 'ΔΙΑΒΑΣΕ', 'ΓΡΑΦΕ': 'ΓΡΑΨΕ', 'ΚΑΛΕΣΑ': 'ΚΑΛΕΣΕ',
}

BLOCK_END = {'ΑΝ': 'ΤΕΛΟΣ_ΑΝ', 'ΕΠΙΛΕΞΕ': 'ΤΕΛΟΣ_ΕΠΙΛΟΓΩΝ', 'ΟΣΟ': 'ΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ',
             'ΓΙΑ': 'ΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ', 'ΑΡΧΗ_ΕΠΑΝΑΛΗΨΗΣ': 'ΜΕΧΡΙΣ_ΟΤΟΥ'}


def suggest(word):
    canon = canonical(word)
    if canon in MISSPELLINGS:
        return MISSPELLINGS[canon]
    close = difflib.get_close_matches(canon, STATEMENT_KEYWORDS + ['ΤΕΛΟΣ_ΑΝ', 'ΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ',
                                                                  'ΑΛΛΙΩΣ', 'ΑΛΛΙΩΣ_ΑΝ'], n=1, cutoff=0.75)
    return close[0] if close else None


class Parser:
    def __init__(self, source, plus=False):
        self.plus = plus
        self.comments = []
        self.tokens = tokenize(source, self.comments, plus)
        self.pos = 0
        self.unit_kind = None

    # ---- helpers ----

    @property
    def tok(self):
        return self.tokens[self.pos]

    def peek(self, k=1):
        return self.tokens[min(self.pos + k, len(self.tokens) - 1)]

    def advance(self):
        t = self.tokens[self.pos]
        if t.kind != 'EOF':
            self.pos += 1
        return t

    def at_kw(self, *words):
        return self.tok.kind == 'KEYWORD' and self.tok.value in words

    def at_op(self, *ops):
        return self.tok.kind == 'OP' and self.tok.value in ops

    def error(self, message, line=None):
        raise SyntaxGlossaError(message, line if line is not None else self.tok.line)

    def found(self):
        t = self.tok
        if t.kind == 'NAME':
            hint = suggest(t.value)
            if hint:
                return f'βρέθηκε «{t.value}» (μήπως εννοείτε {hint};)'
        return f'βρέθηκε «{t.show()}»' if t.kind not in ('NEWLINE', 'EOF') else f'βρέθηκε {t.show()}'

    def expect_kw(self, word, message=None):
        if not self.at_kw(word):
            self.error(message or f'περίμενα {word} και {self.found()}')
        return self.advance()

    def expect_op(self, op, message=None):
        if not self.at_op(op):
            self.error(message or f'περίμενα «{op}» και {self.found()}')
        return self.advance()

    def expect_name(self, what='όνομα'):
        if self.tok.kind == 'KEYWORD':
            self.error(f'η λέξη {self.tok.value} είναι δεσμευμένη και δεν μπορεί να είναι {what}')
        if self.tok.kind != 'NAME':
            self.error(f'περίμενα {what} και {self.found()}')
        return self.advance()

    def end_of_line(self):
        if self.tok.kind == 'NEWLINE':
            self.advance()
        elif self.tok.kind != 'EOF':
            self.error(f'περίμενα το τέλος της γραμμής και {self.found()}')

    def skip_newlines(self):
        while self.tok.kind == 'NEWLINE':
            self.advance()

    # ---- program ----

    def parse(self):
        self.skip_newlines()
        imports, base = [], 1
        while self.plus and self.at_kw('ΧΡΗΣΗ', 'ΑΠΟ', 'ΔΕΙΚΤΕΣ_ΑΠΟ'):
            t = self.advance()
            if t.value == 'ΔΕΙΚΤΕΣ_ΑΠΟ':
                if not (self.tok.kind == 'NUMBER' and self.tok.value in (0, 1)):
                    self.error('μετά το ΔΕΙΚΤΕΣ_ΑΠΟ γράφεται 0 ή 1')
                base = self.advance().value
            elif t.value == 'ΧΡΗΣΗ':
                module = self.dotted()
                alias = None
                if self.at_kw('ΩΣ'):
                    self.advance()
                    alias = self.expect_name('το όνομα μετά το ΩΣ').value
                imports.append(A.Import(t.line, module, [], alias))
            else:
                module = self.dotted()
                self.expect_kw('ΧΡΗΣΗ', f'γράψτε ΑΠΟ {module} ΧΡΗΣΗ όνομα')
                names = []
                while True:
                    name = self.expect_name('όνομα').value
                    alias = None
                    if self.at_kw('ΩΣ'):
                        self.advance()
                        alias = self.expect_name('το όνομα μετά το ΩΣ').value
                    names.append((name, alias))
                    if not self.at_op(','):
                        break
                    self.advance()
                imports.append(A.Import(t.line, module, names))
            self.end_of_line()
            self.skip_newlines()
        if not self.plus and self.tok.kind == 'NAME' and canonical(self.tok.value) in (
                'ΧΡΗΣΗ', 'ΔΕΙΚΤΕΣ_ΑΠΟ'):
            self.error(f'το {self.tok.value} ανήκει στη ΓΛΩΣΣΑ++, όχι στην απλή ΓΛΩΣΣΑ')
        if self.plus and not self.at_kw('ΠΡΟΓΡΑΜΜΑ') and self.tok.kind != 'EOF':
            return self.script(imports, base)
        main = self.unit('program')
        subs = []
        self.skip_newlines()
        while self.tok.kind != 'EOF':
            if self.at_kw('ΣΥΝΑΡΤΗΣΗ'):
                subs.append(self.unit('function'))
            elif self.at_kw('ΔΙΑΔΙΚΑΣΙΑ'):
                subs.append(self.unit('procedure'))
            else:
                self.error(f'μετά το ΤΕΛΟΣ_ΠΡΟΓΡΑΜΜΑΤΟΣ επιτρέπονται μόνο ΣΥΝΑΡΤΗΣΗ και ΔΙΑΔΙΚΑΣΙΑ, '
                           f'{self.found()}')
            self.skip_newlines()
        program = A.Program(main.line, main, subs, imports, base, self.plus)
        program.comments = self.comments
        return program

    def script(self, imports, base):
        """ΓΛΩΣΣΑ++ without ΠΡΟΓΡΑΜΜΑ: statements and subprograms in any order, as a
        Python script or a notebook cell is written."""
        line = self.tok.line
        items, stmts = [], []
        self.unit_kind = 'script'
        while True:
            self.skip_newlines()
            if self.tok.kind == 'EOF':
                break
            if self.at_kw('ΣΥΝΑΡΤΗΣΗ', 'ΔΙΑΔΙΚΑΣΙΑ'):
                u = self.unit('function' if self.tok.value == 'ΣΥΝΑΡΤΗΣΗ' else 'procedure')
                items.append(('unit', u))
                self.unit_kind = 'script'
            else:
                s = self.statement()
                stmts.append(s)
                items.append(('stmt', s))
        main = A.Unit(line, 'script', '', [], None, [], [], stmts)
        program = A.Program(line, main, [u for k, u in items if k == 'unit'], imports, base, True)
        program.script = True
        program.items = items
        program.comments = self.comments
        return program

    def dotted(self):
        parts = [self.expect_name('όνομα βιβλιοθήκης').value]
        while self.at_op('.'):
            self.advance()
            parts.append(self.expect_name('όνομα βιβλιοθήκης').value)
        return '.'.join(parts)

    def unit(self, kind):
        start = self.tok
        params, return_type = [], None
        if kind == 'program':
            self.expect_kw('ΠΡΟΓΡΑΜΜΑ', 'το πρόγραμμα πρέπει να αρχίζει με ΠΡΟΓΡΑΜΜΑ και το όνομά του')
            name = self.expect_name('το όνομα του προγράμματος').value
            end_word = 'ΤΕΛΟΣ_ΠΡΟΓΡΑΜΜΑΤΟΣ'
        elif kind == 'function':
            self.advance()
            name = self.expect_name('το όνομα της συνάρτησης').value
            self.expect_op('(', 'μετά το όνομα της συνάρτησης ακολουθούν οι παράμετροι σε παρενθέσεις')
            params = self.param_list()
            if self.plus and not self.at_op(':'):
                return_type = 'ΑΓΝΩΣΤΟΣ'  # ΓΛΩΣΣΑ++: the type may be left out
            else:
                self.expect_op(':', 'λείπει η άνω κάτω τελεία «:» και ο τύπος της συνάρτησης')
                if not (self.tok.kind == 'KEYWORD' and self.tok.value in RETURN_TYPES):
                    self.error('ο τύπος της συνάρτησης είναι ΑΚΕΡΑΙΑ, ΠΡΑΓΜΑΤΙΚΗ, ΧΑΡΑΚΤΗΡΑΣ ή ΛΟΓΙΚΗ')
                return_type = RETURN_TYPES[self.advance().value]
            end_word = 'ΤΕΛΟΣ_ΣΥΝΑΡΤΗΣΗΣ'
        else:
            self.advance()
            name = self.expect_name('το όνομα της διαδικασίας').value
            if self.at_op('('):
                self.advance()
                params = self.param_list()
            end_word = 'ΤΕΛΟΣ_ΔΙΑΔΙΚΑΣΙΑΣ'
        self.unit_kind = kind
        self.end_of_line()
        self.skip_newlines()

        consts, vars_ = [], []
        if self.at_kw('ΣΤΑΘΕΡΕΣ'):
            self.advance()
            self.end_of_line()
            self.skip_newlines()
            while self.tok.kind == 'NAME' and self.peek().kind == 'OP' and self.peek().value == '=':
                t = self.advance()
                self.advance()
                consts.append(A.ConstDecl(t.line, t.value, self.expression()))
                self.end_of_line()
                self.skip_newlines()
        if self.at_kw('ΜΕΤΑΒΛΗΤΕΣ'):
            self.advance()
            self.end_of_line()
            self.skip_newlines()
            while self.at_kw(*TYPE_SECTIONS):
                section = self.advance().value
                self.expect_op(':', f'μετά το {section} χρειάζεται «:»')
                while True:
                    t = self.expect_name('όνομα μεταβλητής')
                    dims = []
                    if self.at_op('['):
                        self.advance()
                        dims.append(self.expression())
                        while self.at_op(','):
                            self.advance()
                            dims.append(self.expression())
                        self.expect_op(']')
                    vars_.append(A.VarDecl(t.line, t.value, A.TYPE_OF_SECTION[section], dims, t.text))
                    if self.at_op(','):
                        self.advance()
                        continue
                    break
                self.end_of_line()
                self.skip_newlines()
        if not self.at_kw('ΑΡΧΗ'):
            if self.at_kw(*STATEMENT_KEYWORDS) or (self.tok.kind == 'NAME' and self.peek().kind == 'OP'
                                                   and self.peek().value in ('<-', '[')):
                self.error('λείπει το ΑΡΧΗ πριν από τις εντολές')
            if self.at_kw('ΣΤΑΘΕΡΕΣ'):
                self.error('οι ΣΤΑΘΕΡΕΣ γράφονται πριν από τις ΜΕΤΑΒΛΗΤΕΣ')
            if self.at_kw('ΜΕΤΑΒΛΗΤΕΣ'):
                self.error('το ΜΕΤΑΒΛΗΤΕΣ γράφεται μία φορά')
            self.error(f'περίμενα ΑΡΧΗ ή δήλωση μεταβλητών (ΑΚΕΡΑΙΕΣ, ΠΡΑΓΜΑΤΙΚΕΣ, ΧΑΡΑΚΤΗΡΕΣ, '
                       f'ΛΟΓΙΚΕΣ) και {self.found()}')
        self.advance()
        self.end_of_line()
        body = self.block((end_word,), opener=None)
        end_tok = self.expect_kw(end_word, f'λείπει το {end_word}')
        if kind == 'program' and self.tok.kind == 'NAME':
            self.advance()
        self.end_of_line()
        return A.Unit(start.line, kind, name, params, return_type, consts, vars_, body,
                      end_line=end_tok.line)

    def param_list(self):
        params = []
        if self.at_op(')'):
            self.advance()
            return params
        while True:
            params.append(self.expect_name('όνομα παραμέτρου').value)
            if self.at_op(','):
                self.advance()
                continue
            break
        self.expect_op(')')
        return params

    # ---- statements ----

    def block(self, terminators, opener):
        """Statements up to one of `terminators` (not consumed).

        `opener` is (word, line) of the statement that opened the block, for the
        message when its end word is missing."""
        body = []
        while True:
            self.skip_newlines()
            t = self.tok
            if t.kind == 'KEYWORD' and t.value in terminators:
                return body
            if t.kind == 'EOF' or (t.kind == 'KEYWORD' and t.value in (
                    'ΤΕΛΟΣ_ΠΡΟΓΡΑΜΜΑΤΟΣ', 'ΤΕΛΟΣ_ΣΥΝΑΡΤΗΣΗΣ', 'ΤΕΛΟΣ_ΔΙΑΔΙΚΑΣΙΑΣ', 'ΤΕΛΟΣ_ΑΝ',
                    'ΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ', 'ΤΕΛΟΣ_ΕΠΙΛΟΓΩΝ', 'ΜΕΧΡΙΣ_ΟΤΟΥ', 'ΑΛΛΙΩΣ', 'ΑΛΛΙΩΣ_ΑΝ',
                    'ΠΕΡΙΠΤΩΣΗ', 'ΣΥΝΑΡΤΗΣΗ', 'ΔΙΑΔΙΚΑΣΙΑ')):
                if opener is not None:
                    word, line = opener
                    self.error(f'λείπει το {BLOCK_END[word]} για το {word} αυτής της γραμμής', line)
                if t.kind == 'EOF':
                    self.error(f'λείπει το {terminators[0]}')
                self.error(f'το {t.value} εδώ δεν κλείνει κάποια εντολή που άνοιξε')
            body.append(self.statement())

    def statement(self):
        t = self.tok
        if t.kind == 'NAME':
            nxt = self.peek()
            if self.plus and nxt.kind == 'OP' and nxt.value in ('<-', '[', '.', '('):
                return self.plus_statement()
            if nxt.kind == 'OP' and nxt.value in ('<-', '['):
                return self.assignment()
            if canonical(t.value) == 'ΤΕΛΟΣ' and nxt.kind == 'KEYWORD':
                self.error(f'γράψτε ΤΕΛΟΣ_{nxt.value} με κάτω παύλα, χωρίς κενό')
            if nxt.kind == 'OP' and nxt.value == '=':
                self.error(f'η εκχώρηση γράφεται με <- και όχι με =: {t.value} <- ...')
            hint = suggest(t.value)
            if hint:
                self.error(f'άγνωστη εντολή «{t.value}», μήπως εννοείτε {hint};')
            self.error(f'άγνωστη εντολή «{t.value}»')
        if t.kind != 'KEYWORD':
            self.error(f'περίμενα εντολή και {self.found()}')
        word = t.value
        if word == 'ΓΙΑ_ΚΑΘΕ':
            self.advance()
            var = self.expect_name('τη μεταβλητή της ΓΙΑ_ΚΑΘΕ').value
            more = []
            while self.at_op(','):
                self.advance()
                more.append(self.expect_name('μεταβλητή της ΓΙΑ_ΚΑΘΕ').value)
            self.expect_kw('ΣΤΟ', f'γράψτε ΓΙΑ_ΚΑΘΕ {var} ΣΤΟ λίστα')
            iterable = self.expression()
            self.optional_newline()
            body = self.block(('ΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ',), ('ΓΙΑ_ΚΑΘΕ', t.line))
            self.advance()
            self.end_of_line()
            return A.ForEach(t.line, var, iterable, body, more)
        if word in ('ΔΙΑΚΟΠΗ', 'ΣΥΝΕΧΙΣΕ'):
            self.advance()
            self.end_of_line()
            return A.Break(t.line) if word == 'ΔΙΑΚΟΠΗ' else A.Continue(t.line)
        if word == 'ΕΠΙΣΤΡΕΨΕ':
            self.advance()
            if self.unit_kind in ('program', 'script'):
                self.error('το ΕΠΙΣΤΡΕΨΕ γράφεται μέσα σε ΣΥΝΑΡΤΗΣΗ ή ΔΙΑΔΙΚΑΣΙΑ')
            value = None
            if self.tok.kind not in ('NEWLINE', 'EOF'):
                if self.unit_kind == 'procedure':
                    self.error('το ΕΠΙΣΤΡΕΨΕ σε διαδικασία δεν παίρνει τιμή')
                value = self.expression()
            elif self.unit_kind == 'function':
                self.error('το ΕΠΙΣΤΡΕΨΕ σε συνάρτηση χρειάζεται την τιμή που επιστρέφει')
            self.end_of_line()
            return A.Return(t.line, value)
        if word == 'ΓΡΑΨΕ':
            self.advance()
            items = []
            if self.tok.kind not in ('NEWLINE', 'EOF'):
                items.append(self.expression())
                while self.at_op(','):
                    self.advance()
                    items.append(self.expression())
            self.end_of_line()
            return A.Write(t.line, items)
        if word == 'ΔΙΑΒΑΣΕ':
            self.advance()
            targets = [self.target()]
            while self.at_op(','):
                self.advance()
                targets.append(self.target())
            self.end_of_line()
            return A.Read(t.line, targets)
        if word == 'ΑΝ':
            return self.if_statement()
        if word == 'ΕΠΙΛΕΞΕ':
            return self.select_statement()
        if word == 'ΟΣΟ':
            self.advance()
            cond = self.expression()
            self.expect_kw('ΕΠΑΝΑΛΑΒΕ', 'λείπει το ΕΠΑΝΑΛΑΒΕ μετά τη συνθήκη της ΟΣΟ')
            self.optional_newline()
            body = self.block(('ΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ',), ('ΟΣΟ', t.line))
            self.advance()
            self.end_of_line()
            return A.While(t.line, cond, body)
        if word == 'ΑΡΧΗ_ΕΠΑΝΑΛΗΨΗΣ':
            self.advance()
            self.optional_newline()
            body = self.block(('ΜΕΧΡΙΣ_ΟΤΟΥ',), ('ΑΡΧΗ_ΕΠΑΝΑΛΗΨΗΣ', t.line))
            until = self.advance()
            cond = self.expression()
            self.end_of_line()
            return A.RepeatUntil(t.line, body, cond, until.line)
        if word == 'ΓΙΑ':
            self.advance()
            var = self.expect_name('τη μεταβλητή της ΓΙΑ').value
            self.expect_kw('ΑΠΟ', f'περίμενα ΑΠΟ μετά τη μεταβλητή της ΓΙΑ και {self.found()}')
            start = self.expression()
            self.expect_kw('ΜΕΧΡΙ', f'περίμενα ΜΕΧΡΙ και {self.found()}')
            end = self.expression()
            step = None
            if self.at_kw('ΜΕ_ΒΗΜΑ'):
                self.advance()
                step = self.expression()
            self.optional_newline()
            body = self.block(('ΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ',), ('ΓΙΑ', t.line))
            self.advance()
            self.end_of_line()
            return A.For(t.line, var, start, end, step, body)
        if word == 'ΚΑΛΕΣΕ':
            self.advance()
            name = self.expect_name('το όνομα της διαδικασίας').value
            args = []
            if self.at_op('('):
                self.advance()
                args = self.arguments()
            self.end_of_line()
            return A.CallProc(t.line, name, args)
        if word in ('ΤΟΤΕ', 'ΕΠΑΝΑΛΑΒΕ'):
            self.error(f'το {word} εδώ δεν ακολουθεί συνθήκη')
        if word in ('ΧΡΗΣΗ', 'ΔΕΙΚΤΕΣ_ΑΠΟ'):
            self.error(f'το {word} γράφεται στην αρχή, πριν από το ΠΡΟΓΡΑΜΜΑ')
        self.error(f'η λέξη {word} δεν ξεκινά εντολή')

    def optional_newline(self):
        if self.tok.kind == 'NEWLINE':
            self.advance()

    def target(self):
        t = self.expect_name('μεταβλητή')
        if self.at_op('['):
            self.advance()
            indices = [self.expression()]
            while self.at_op(','):
                self.advance()
                indices.append(self.expression())
            self.expect_op(']')
            return A.Index(t.line, t.value, indices)
        return A.Name(t.line, t.value)

    def assignment(self):
        target = self.target()
        if self.at_op('='):
            self.error('η εκχώρηση γράφεται με <- και όχι με =')
        self.expect_op('<-')
        value = self.expression()
        self.end_of_line()
        return A.Assign(target.line, target, value)

    def plus_statement(self):
        """ΓΛΩΣΣΑ++: an assignment to a name, element or attribute, or a library call."""
        line = self.tok.line
        target = self.postfix(self.advance())
        if self.at_op('<-'):
            if not isinstance(target, (A.Name, A.Index, A.Subscript, A.Attr)):
                self.error('αριστερά από το <- γράφεται μεταβλητή, στοιχείο ή ιδιότητα')
            self.advance()
            value = self.expression()
            self.end_of_line()
            return A.Assign(line, target, value)
        if self.at_op('='):
            self.error('η εκχώρηση γράφεται με <- και όχι με =')
        if isinstance(target, (A.Call, A.CallExpr)):
            self.end_of_line()
            return A.ExprStmt(line, target)
        self.error(f'περίμενα <- ή κλήση και {self.found()}')

    def if_statement(self):
        t = self.advance()
        branches = []
        cond = self.expression()
        self.expect_kw('ΤΟΤΕ', 'λείπει το ΤΟΤΕ μετά τη συνθήκη του ΑΝ')
        self.optional_newline()
        body = self.block(('ΑΛΛΙΩΣ_ΑΝ', 'ΑΛΛΙΩΣ', 'ΤΕΛΟΣ_ΑΝ'), ('ΑΝ', t.line))
        branches.append((cond, body))
        orelse = None
        while self.at_kw('ΑΛΛΙΩΣ_ΑΝ'):
            self.advance()
            cond = self.expression()
            self.expect_kw('ΤΟΤΕ', 'λείπει το ΤΟΤΕ μετά τη συνθήκη του ΑΛΛΙΩΣ_ΑΝ')
            self.optional_newline()
            body = self.block(('ΑΛΛΙΩΣ_ΑΝ', 'ΑΛΛΙΩΣ', 'ΤΕΛΟΣ_ΑΝ'), ('ΑΝ', t.line))
            branches.append((cond, body))
        if self.at_kw('ΑΛΛΙΩΣ'):
            else_line = self.advance().line
            if self.at_kw('ΑΝ'):
                self.error('γράψτε ΑΛΛΙΩΣ_ΑΝ με κάτω παύλα, ή ΑΝ σε νέα γραμμή με δικό του ΤΕΛΟΣ_ΑΝ',
                           else_line)
            self.optional_newline()
            orelse = self.block(('ΤΕΛΟΣ_ΑΝ',), ('ΑΝ', t.line))
            if self.at_kw('ΑΛΛΙΩΣ', 'ΑΛΛΙΩΣ_ΑΝ'):
                self.error('μετά το ΑΛΛΙΩΣ δεν μπορεί να υπάρχει άλλο ΑΛΛΙΩΣ ή ΑΛΛΙΩΣ_ΑΝ')
        self.expect_kw('ΤΕΛΟΣ_ΑΝ')
        self.end_of_line()
        return A.If(t.line, branches, orelse)

    def select_statement(self):
        t = self.advance()
        subject = self.expression()
        self.end_of_line()
        self.skip_newlines()
        cases, orelse = [], None
        while self.at_kw('ΠΕΡΙΠΤΩΣΗ'):
            case_line = self.advance().line
            if self.at_kw('ΑΛΛΙΩΣ'):
                self.advance()
                self.optional_newline()
                orelse = self.block(('ΤΕΛΟΣ_ΕΠΙΛΟΓΩΝ',), ('ΕΠΙΛΕΞΕ', t.line))
                if self.at_kw('ΠΕΡΙΠΤΩΣΗ'):
                    self.error('η ΠΕΡΙΠΤΩΣΗ ΑΛΛΙΩΣ γράφεται τελευταία')
                break
            items = [self.case_item(case_line)]
            while self.at_op(','):
                self.advance()
                items.append(self.case_item(case_line))
            self.optional_newline()
            body = self.block(('ΠΕΡΙΠΤΩΣΗ', 'ΤΕΛΟΣ_ΕΠΙΛΟΓΩΝ'), ('ΕΠΙΛΕΞΕ', t.line))
            cases.append((items, body))
        if not cases and orelse is None:
            self.error('μετά το ΕΠΙΛΕΞΕ χρειάζεται τουλάχιστον μία ΠΕΡΙΠΤΩΣΗ')
        self.expect_kw('ΤΕΛΟΣ_ΕΠΙΛΟΓΩΝ', f'λείπει το ΤΕΛΟΣ_ΕΠΙΛΟΓΩΝ για το ΕΠΙΛΕΞΕ της γραμμής {t.line}')
        self.end_of_line()
        return A.Select(t.line, subject, cases, orelse)

    def case_item(self, line):
        if self.at_op(*COMPARE):
            op = self.advance().value
            return A.CaseItem(line, 'compare', self.additive(), op=op)
        a = self.additive()
        if self.at_op('..'):
            self.advance()
            return A.CaseItem(line, 'range', a, self.additive())
        return A.CaseItem(line, 'value', a)

    def arguments(self):
        args = []
        if self.at_op(')'):
            self.advance()
            return args
        args.append(self.expression())
        while self.at_op(','):
            self.advance()
            args.append(self.expression())
        self.expect_op(')', f'λείπει η παρένθεση «)» και {self.found()}')
        return args

    # ---- expressions, lowest precedence first ----

    def expression(self):
        return self.or_expr()

    def or_expr(self):
        left = self.and_expr()
        while self.at_kw('Η'):
            line = self.advance().line
            left = A.Binary(line, 'Η', left, self.and_expr())
        return left

    def and_expr(self):
        left = self.not_expr()
        while self.at_kw('ΚΑΙ'):
            line = self.advance().line
            left = A.Binary(line, 'ΚΑΙ', left, self.not_expr())
        return left

    def not_expr(self):
        if self.at_kw('ΟΧΙ'):
            line = self.advance().line
            return A.Unary(line, 'ΟΧΙ', self.not_expr())
        return self.comparison()

    def comparison(self):
        left = self.additive()
        if self.at_op(*COMPARE) or self.at_kw('ΣΤΟ'):
            op_tok = self.advance()   # ΣΤΟ: ΓΛΩΣΣΑ++ "is in", as Python's in
            right = self.additive()
            if self.at_op(*COMPARE) or self.at_kw('ΣΤΟ'):
                self.error('δεν γράφεται διπλή σύγκριση όπως 0 < Χ < 5, γράψτε 0 < Χ ΚΑΙ Χ < 5')
            return A.Binary(op_tok.line, op_tok.value, left, right)
        return left

    def additive(self):
        left = self.multiplicative()
        while self.at_op('+', '-'):
            t = self.advance()
            left = A.Binary(t.line, t.value, left, self.multiplicative())
        return left

    def multiplicative(self):
        left = self.unary()
        while self.at_op('*', '/') or self.at_kw('DIV', 'MOD', 'PDIV', 'PMOD'):
            t = self.advance()
            left = A.Binary(t.line, t.value, left, self.unary())
        return left

    def unary(self):
        if self.at_op('-', '+'):
            t = self.advance()
            return A.Unary(t.line, t.value, self.unary())
        return self.power()

    def power(self):
        # Same precedence evaluates left to right, as the book says, so 2^3^2 = (2^3)^2.
        left = self.atom()
        while self.at_op('^'):
            t = self.advance()
            if self.at_op('-', '+'):
                s = self.advance()
                right = A.Unary(s.line, s.value, self.atom())
            else:
                right = self.atom()
            left = A.Binary(t.line, '^', left, right)
        return left

    def atom(self):
        t = self.tok
        if t.kind == 'NUMBER':
            self.advance()
            return A.Num(t.line, t.value)
        if t.kind == 'STRING':
            self.advance()
            return A.Str(t.line, t.value)
        if t.kind == 'KEYWORD' and t.value == 'ΤΙΠΟΤΑ':
            self.advance()
            return A.NoneLit(t.line)
        if t.kind == 'KEYWORD' and t.value in ('ΑΛΗΘΗΣ', 'ΨΕΥΔΗΣ'):
            self.advance()
            return A.Bool(t.line, t.value == 'ΑΛΗΘΗΣ')
        if t.kind == 'OP' and t.value == '(':
            self.advance()
            e = self.expression()
            self.expect_op(')', f'λείπει η παρένθεση «)» και {self.found()}')
            return e
        if t.kind == 'NAME':
            return self.postfix(self.advance())
        if self.plus and t.kind == 'OP' and t.value == '[':
            self.advance()
            items = []
            if not self.at_op(']'):
                items.append(self.expression())
                while self.at_op(','):
                    self.advance()
                    items.append(self.expression())
            self.expect_op(']', f'λείπει η αγκύλη «]» και {self.found()}')
            return A.ListLit(t.line, items)
        if self.plus and t.kind == 'OP' and t.value == '{':
            self.advance()
            items = []
            while not self.at_op('}'):
                key = self.expression()
                self.expect_op(':', 'σε λεξικό κάθε στοιχείο γράφεται κλειδί: τιμή')
                items.append((key, self.expression()))
                if not self.at_op(','):
                    break
                self.advance()
            self.expect_op('}', f'λείπει το «}}» και {self.found()}')
            return A.DictLit(t.line, items)
        if t.kind == 'KEYWORD':
            self.error(f'η λέξη {t.value} δεν μπορεί να βρίσκεται μέσα σε έκφραση')
        self.error(f'περίμενα τιμή ή μεταβλητή και {self.found()}')

    def postfix(self, name_tok):
        """A name followed by calls, indices and, in ΓΛΩΣΣΑ++, .attributes."""
        line = name_tok.line
        node = A.Name(line, name_tok.value)
        while True:
            if self.at_op('('):
                self.advance()
                args, kwargs = self.call_arguments()
                if isinstance(node, A.Name):
                    node = A.Call(line, node.id, args, kwargs)
                else:
                    node = A.CallExpr(line, node, args, kwargs)
            elif self.at_op('['):
                self.advance()
                indices = [self.index_item()]
                while self.at_op(','):
                    self.advance()
                    indices.append(self.index_item())
                self.expect_op(']', f'λείπει η αγκύλη «]» και {self.found()}')
                if isinstance(node, A.Name):
                    node = A.Index(line, node.id, indices)
                else:
                    node = A.Subscript(line, node, indices)
            elif self.plus and self.at_op('.'):
                self.advance()
                node = A.Attr(line, node, self.expect_name('όνομα μετά την τελεία').value)
            else:
                return node
            if not self.plus:
                return node

    def index_item(self):
        """An index, or in ΓΛΩΣΣΑ++ a part of a list: α..β, α.., ..β (both ends included)."""
        line = self.tok.line
        if self.plus and self.at_op('..'):
            self.advance()
            return A.SliceItem(line, None, self.expression())
        e = self.expression()
        if self.plus and self.at_op('..'):
            self.advance()
            hi = None if self.at_op(']', ',') else self.expression()
            return A.SliceItem(line, e, hi)
        return e

    def call_arguments(self):
        """Arguments up to ')'. In ΓΛΩΣΣΑ++ `όνομα = τιμή` is a keyword argument."""
        args, kwargs = [], []
        if self.at_op(')'):
            self.advance()
            return args, kwargs
        while True:
            if self.plus and self.tok.kind == 'NAME' and self.peek().kind == 'OP' and self.peek().value == '=':
                name = self.advance().value
                self.advance()
                kwargs.append((name, self.expression()))
            else:
                if kwargs:
                    self.error('οι ονομαστικές παράμετροι (όνομα = τιμή) γράφονται τελευταίες')
                args.append(self.expression())
            if not self.at_op(','):
                break
            self.advance()
        self.expect_op(')', f'λείπει η παρένθεση «)» και {self.found()}')
        return args, kwargs


def parse(source, plus=False):
    return Parser(source, plus).parse()
