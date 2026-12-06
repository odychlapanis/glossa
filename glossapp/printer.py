"""Writes a syntax tree back as ΓΛΩΣΣΑ++ text, in one standard layout.

The layout is the reference for round trips: a program and its translation
there and back must print the same. Keywords in capitals, `<-`, two spaces per
level, one statement per line, comments where they were.
"""

from . import ast as A

TYPE_SECTION = {'ΑΚΕΡΑΙΑ': 'ΑΚΕΡΑΙΕΣ', 'ΠΡΑΓΜΑΤΙΚΗ': 'ΠΡΑΓΜΑΤΙΚΕΣ',
                'ΧΑΡΑΚΤΗΡΑΣ': 'ΧΑΡΑΚΤΗΡΕΣ', 'ΛΟΓΙΚΗ': 'ΛΟΓΙΚΕΣ'}
OPS = {'Η': 'Ή', 'PDIV': 'pDIV', 'PMOD': 'pMOD'}

# ΓΛΩΣΣΑ precedence, lowest first.
L_OR, L_AND, L_NOT, L_CMP, L_ADD, L_MUL, L_UNARY, L_POW, L_ATOM = range(1, 10)
BINARY_LEVEL = {'Η': L_OR, 'ΚΑΙ': L_AND, '=': L_CMP, '<>': L_CMP, '<': L_CMP, '>': L_CMP,
                '<=': L_CMP, '>=': L_CMP, 'ΣΤΟ': L_CMP, '+': L_ADD, '-': L_ADD, '*': L_MUL, '/': L_MUL,
                'DIV': L_MUL, 'MOD': L_MUL, 'PDIV': L_MUL, 'PMOD': L_MUL, '^': L_POW}
STEP = '  '


def string(value):
    if "'" not in value:
        return f"'{value}'"
    return f'"{value}"'


class Printer:
    def __init__(self, program):
        self.program = program
        self.comments = sorted(getattr(program, 'comments', []))
        self.lines = []
        self.indent = 0

    # ---- output with comments ----

    def emit(self, text, line=None):
        if line is not None:
            self.flush(line)
            for k, (cl, ctext, whole) in enumerate(self.comments):
                if cl == line and not whole:
                    text += f'  !{ctext}'
                    del self.comments[k]
                    break
        self.lines.append(STEP * self.indent + text)

    def flush(self, before):
        while self.comments and self.comments[0][0] < before:
            _, ctext, _ = self.comments.pop(0)
            self.lines.append(STEP * self.indent + f'!{ctext}')

    # ---- program ----

    def text(self):
        p = self.program
        first = p.main.line if p.main is not None else 1
        if p.imports:
            first = min(first, p.imports[0].line)
        self.flush(first)
        for imp in p.imports:
            if imp.names:
                names = ', '.join(n + (f' ΩΣ {a}' if a else '') for n, a in imp.names)
                self.emit(f'ΑΠΟ {imp.module} ΧΡΗΣΗ {names}', imp.line)
            else:
                self.emit(f'ΧΡΗΣΗ {imp.module}' + (f' ΩΣ {imp.alias}' if imp.alias else ''), imp.line)
        if getattr(p, 'base', 1) == 0:
            self.emit('ΔΕΙΚΤΕΣ_ΑΠΟ 0')
        if getattr(p, 'script', False):
            for kind, item in p.items:
                if kind == 'unit':
                    self.unit(item)
                else:
                    self.statement(item)
        else:
            self.unit(p.main)
            for u in p.subprograms:
                self.lines.append('')
                self.unit(u)
        self.flush(10 ** 9)
        return '\n'.join(self.lines) + '\n'

    def unit(self, u):
        if u.kind == 'program':
            self.emit(f'ΠΡΟΓΡΑΜΜΑ {u.name}', u.line)
        elif u.kind == 'function':
            head = f'ΣΥΝΑΡΤΗΣΗ {u.name}({", ".join(u.params)})'
            if u.return_type in TYPE_SECTION:
                head += f': {u.return_type}'
            self.emit(head, u.line)
        else:
            self.emit(f'ΔΙΑΔΙΚΑΣΙΑ {u.name}' + (f'({", ".join(u.params)})' if u.params else ''), u.line)
        if u.consts:
            self.emit('ΣΤΑΘΕΡΕΣ')
            self.indent += 1
            for c in u.consts:
                self.emit(f'{c.name} = {self.expr(c.value)}', c.line)
            self.indent -= 1
        decls = self.ordered_decls(u)
        if decls:
            self.emit('ΜΕΤΑΒΛΗΤΕΣ')
            self.indent += 1
            k = 0
            while k < len(decls):
                ty = decls[k].type
                group = []
                while k < len(decls) and decls[k].type == ty:
                    group.append(decls[k])
                    k += 1
                items = ', '.join(d.name + (f'[{", ".join(self.expr(x) for x in d.dims)}]' if d.dims else '')
                                  for d in group)
                self.emit(f'{TYPE_SECTION[ty]}: {items}', group[0].line)
            self.indent -= 1
        self.emit('ΑΡΧΗ')
        self.block(u.body)
        end = {'program': 'ΤΕΛΟΣ_ΠΡΟΓΡΑΜΜΑΤΟΣ', 'function': 'ΤΕΛΟΣ_ΣΥΝΑΡΤΗΣΗΣ',
               'procedure': 'ΤΕΛΟΣ_ΔΙΑΔΙΚΑΣΙΑΣ'}[u.kind]
        self.emit(end)

    @staticmethod
    def ordered_decls(u):
        """Parameters first, in their order, then the other variables as declared."""
        by_name = {v.name: v for v in u.vars}
        first = [by_name[p] for p in u.params if p in by_name]
        return first + [v for v in u.vars if v.name not in u.params]

    # ---- statements ----

    def block(self, stmts):
        self.indent += 1
        for s in stmts:
            self.statement(s)
        self.indent -= 1

    def statement(self, s):
        e = self.expr
        if isinstance(s, A.Assign):
            self.emit(f'{e(s.target)} <- {e(s.value)}', s.line)
        elif isinstance(s, A.Write):
            self.emit('ΓΡΑΨΕ' + (' ' + ', '.join(e(x) for x in s.items) if s.items else ''), s.line)
        elif isinstance(s, A.Read):
            self.emit('ΔΙΑΒΑΣΕ ' + ', '.join(e(x) for x in s.targets), s.line)
        elif isinstance(s, A.If):
            for k, (cond, body) in enumerate(s.branches):
                self.emit(f'{"ΑΝ" if k == 0 else "ΑΛΛΙΩΣ_ΑΝ"} {e(cond)} ΤΟΤΕ', s.line if k == 0 else cond.line)
                self.block(body)
            if s.orelse is not None:
                self.emit('ΑΛΛΙΩΣ')
                self.block(s.orelse)
            self.emit('ΤΕΛΟΣ_ΑΝ')
        elif isinstance(s, A.Select):
            self.emit(f'ΕΠΙΛΕΞΕ {e(s.subject)}', s.line)
            self.indent += 1
            for items, body in s.cases:
                self.emit('ΠΕΡΙΠΤΩΣΗ ' + ', '.join(self.case_item(it) for it in items), items[0].line)
                self.block(body)
            if s.orelse is not None:
                self.emit('ΠΕΡΙΠΤΩΣΗ ΑΛΛΙΩΣ')
                self.block(s.orelse)
            self.indent -= 1
            self.emit('ΤΕΛΟΣ_ΕΠΙΛΟΓΩΝ')
        elif isinstance(s, A.While):
            self.emit(f'ΟΣΟ {e(s.cond)} ΕΠΑΝΑΛΑΒΕ', s.line)
            self.block(s.body)
            self.emit('ΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ')
        elif isinstance(s, A.RepeatUntil):
            self.emit('ΑΡΧΗ_ΕΠΑΝΑΛΗΨΗΣ', s.line)
            self.block(s.body)
            self.emit(f'ΜΕΧΡΙΣ_ΟΤΟΥ {e(s.cond)}', s.until_line or None)
        elif isinstance(s, A.For):
            step = f' ΜΕ_ΒΗΜΑ {e(s.step)}' if s.step is not None else ''
            self.emit(f'ΓΙΑ {s.var} ΑΠΟ {e(s.start)} ΜΕΧΡΙ {e(s.end)}{step}', s.line)
            self.block(s.body)
            self.emit('ΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ')
        elif isinstance(s, A.ForEach):
            self.emit(f'ΓΙΑ_ΚΑΘΕ {", ".join(s.names)} ΣΤΟ {e(s.iterable)}', s.line)
            self.block(s.body)
            self.emit('ΤΕΛΟΣ_ΕΠΑΝΑΛΗΨΗΣ')
        elif isinstance(s, A.CallProc):
            self.emit(f'ΚΑΛΕΣΕ {s.name}' + (f'({", ".join(e(a) for a in s.args)})' if s.args else ''), s.line)
        elif isinstance(s, A.Break):
            self.emit('ΔΙΑΚΟΠΗ', s.line)
        elif isinstance(s, A.Continue):
            self.emit('ΣΥΝΕΧΙΣΕ', s.line)
        elif isinstance(s, A.Return):
            self.emit('ΕΠΙΣΤΡΕΨΕ' + (f' {e(s.value)}' if s.value is not None else ''), s.line)
        elif isinstance(s, A.ExprStmt):
            self.emit(e(s.value), s.line)
        else:
            raise AssertionError(s)

    def case_item(self, it):
        if it.kind == 'value':
            return self.expr(it.a, L_ADD)
        if it.kind == 'range':
            return f'{self.expr(it.a, L_ADD)}..{self.expr(it.b, L_ADD)}'
        return f'{it.op} {self.expr(it.a, L_ADD)}'

    # ---- expressions ----

    def expr(self, e, need=0):
        text, level = self._expr(e)
        return f'({text})' if level < need else text

    def args(self, args, kwargs):
        return ', '.join([self.expr(a) for a in args] + [f'{k} = {self.expr(v)}' for k, v in kwargs])

    def _expr(self, e):
        if isinstance(e, A.Num):
            return (str(e.value) if isinstance(e.value, int) else repr(e.value)), L_ATOM
        if isinstance(e, A.Str):
            return string(e.value), L_ATOM
        if isinstance(e, A.Bool):
            return ('ΑΛΗΘΗΣ' if e.value else 'ΨΕΥΔΗΣ'), L_ATOM
        if isinstance(e, A.NoneLit):
            return 'ΤΙΠΟΤΑ', L_ATOM
        if isinstance(e, A.SliceItem):
            lo = '' if e.lo is None else self.expr(e.lo, L_ADD)
            hi = '' if e.hi is None else self.expr(e.hi, L_ADD)
            return f'{lo}..{hi}', L_ATOM
        if isinstance(e, A.Name):
            return e.id, L_ATOM
        if isinstance(e, A.Index):
            return f'{e.name}[{", ".join(self.expr(i) for i in e.indices)}]', L_ATOM
        if isinstance(e, A.Call):
            return f'{e.func}({self.args(e.args, e.kwargs)})', L_ATOM
        if isinstance(e, A.CallExpr):
            return f'{self.expr(e.func, L_ATOM)}({self.args(e.args, e.kwargs)})', L_ATOM
        if isinstance(e, A.Attr):
            return f'{self.expr(e.value, L_ATOM)}.{e.attr}', L_ATOM
        if isinstance(e, A.Subscript):
            return f'{self.expr(e.value, L_ATOM)}[{", ".join(self.expr(i) for i in e.indices)}]', L_ATOM
        if isinstance(e, A.ListLit):
            return f'[{", ".join(self.expr(i) for i in e.items)}]', L_ATOM
        if isinstance(e, A.DictLit):
            return '{' + ', '.join(f'{self.expr(k)}: {self.expr(v)}' for k, v in e.items) + '}', L_ATOM
        if isinstance(e, A.Unary):
            if e.op == 'ΟΧΙ':
                return f'ΟΧΙ {self.expr(e.operand, L_NOT)}', L_NOT
            return f'{e.op}{self.expr(e.operand, L_UNARY)}', L_UNARY
        if isinstance(e, A.Binary):
            level = BINARY_LEVEL[e.op]
            op = OPS.get(e.op, e.op)
            if e.op == '^':
                # The right side of ^ is a value, or a signed value.
                r = e.right
                if isinstance(r, A.Unary) and r.op in '-+' and self._expr(r.operand)[1] == L_ATOM:
                    right = f'{r.op}{self.expr(r.operand)}'
                else:
                    right = self.expr(r, L_ATOM)
                return f'{self.expr(e.left, L_POW)} ^ {right}', L_POW
            if level == L_CMP:
                return f'{self.expr(e.left, L_ADD)} {op} {self.expr(e.right, L_ADD)}', L_CMP
            return f'{self.expr(e.left, level)} {op} {self.expr(e.right, level + 1)}', level
        raise AssertionError(e)


def to_glossa(program):
    return Printer(program).text()
