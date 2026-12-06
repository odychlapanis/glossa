"""Checks names and types before translation, with plain Greek messages.

Sets `.ty` on every expression node: 'ΑΚΕΡΑΙΑ', 'ΠΡΑΓΜΑΤΙΚΗ', 'ΧΑΡΑΚΤΗΡΑΣ',
'ΛΟΓΙΚΗ', or ('ΠΙΝΑΚΑΣ', type, ndims) for a whole array.
"""

from dataclasses import dataclass, field

from . import ast as A
from .errors import SemanticGlossaError
from .lexer import canonical

INT, REAL, STR, BOOL = 'ΑΚΕΡΑΙΑ', 'ΠΡΑΓΜΑΤΙΚΗ', 'ΧΑΡΑΚΤΗΡΑΣ', 'ΛΟΓΙΚΗ'
ANY = 'ΑΓΝΩΣΤΟΣ'  # ΓΛΩΣΣΑ++: a value whose type is known only when the program runs
NUMERIC = (INT, REAL)

# Built-in functions: canonical name -> (result type, or None for "same as argument")
BUILTINS = {
    'ΗΜ': REAL, 'ΣΥΝ': REAL, 'ΕΦ': REAL, 'Τ_Ρ': REAL, 'ΛΟΓ': REAL, 'Ε': REAL,
    'Α_Μ': INT, 'Α_Τ': None,
}

TYPE_WORD = {INT: 'ακέραια', REAL: 'πραγματική', STR: 'αλφαριθμητική', BOOL: 'λογική',
             ANY: 'χωρίς δηλωμένο τύπο'}


def describe(ty):
    if isinstance(ty, tuple):
        return f'πίνακας ({TYPE_WORD[ty[1]]})'
    return TYPE_WORD.get(ty, str(ty))


@dataclass
class Symbol:
    name: str
    kind: str          # 'var', 'const', 'param', 'result', 'import'
    type: str
    dims: list = field(default_factory=list)   # sizes of an array, ints
    value: object = None                       # constant value
    implicit: bool = False                     # ΓΛΩΣΣΑ++: not declared, created by use

    @property
    def ty(self):
        return ('ΠΙΝΑΚΑΣ', self.type, len(self.dims)) if self.dims else self.type


def builtin_key(name):
    key = canonical(name)
    return key if key in BUILTINS else None


class Checker:
    def __init__(self, program):
        self.program = program
        self.plus = getattr(program, 'plus', False)
        self.globals = {}
        for imp in getattr(program, 'imports', []):
            if imp.names:
                for name, alias in imp.names:
                    self.globals[alias or name] = Symbol(alias or name, 'import', ANY)
            else:
                bound = imp.alias or imp.module.split('.')[0]
                self.globals[bound] = Symbol(bound, 'import', ANY)
        self.units = {}
        for unit in [program.main] + program.subprograms:
            if unit.name in self.units:
                raise SemanticGlossaError(f'το όνομα {unit.name} χρησιμοποιείται δύο φορές', unit.line)
            self.units[unit.name] = unit

    def error(self, message, line):
        raise SemanticGlossaError(message, line)

    def check(self):
        # Declarations of every unit first, so calls can see parameter types.
        self.scopes = {}
        for unit in [self.program.main] + self.program.subprograms:
            self.scopes[unit.name] = self.declare(unit)
        # ΓΛΩΣΣΑ++: undeclared variables, once every unit is declared, so that a value
        # from a function written further down (χ <- Φ(2)) can be typed.
        if self.plus:
            for unit in [self.program.main] + self.program.subprograms:
                self.unit = unit
                self.scope = self.scopes[unit.name]
                self.implicit_variables(unit, self.scope)
        for unit in [self.program.main] + self.program.subprograms:
            self.unit = unit
            self.loops = 0
            self.scope = self.scopes[unit.name]
            for stmt in unit.body:
                self.statement(stmt)
        return self.scopes

    # ---- declarations ----

    def declare(self, unit):
        scope = {}
        self.scope = scope
        self.unit = unit
        for c in unit.consts:
            if c.name in scope:
                self.error(f'η σταθερά {c.name} δηλώνεται δύο φορές'
                           f' (κεφαλαία, πεζά και τόνοι δεν διαφέρουν στα ονόματα)', c.line)
            ty = self.expr(c.value)
            value = self.const_value(c.value)
            if value is None:
                self.error(f'η τιμή της σταθεράς {c.name} πρέπει να είναι σταθερή τιμή', c.line)
            scope[c.name] = Symbol(c.name, 'const', ty, value=value)
        for v in unit.vars:
            if v.name in scope:
                written = v.written or v.name
                if written != v.name:
                    self.error(f'η μεταβλητή {written} έχει ήδη δηλωθεί ως {v.name}'
                               f' (κεφαλαία, πεζά και τόνοι δεν διαφέρουν στα ονόματα)', v.line)
                self.error(f'η μεταβλητή {v.name} δηλώνεται δύο φορές', v.line)
            if v.name == unit.name and unit.kind != 'program':
                self.error(f'το όνομα {v.name} είναι το όνομα της συνάρτησης ή διαδικασίας', v.line)
            dims = []
            for d in v.dims:
                self.expr(d)
                size = self.const_value(d)
                if not isinstance(size, int) or isinstance(size, bool) or size < 1:
                    self.error(f'το μέγεθος του πίνακα {v.name} πρέπει να είναι θετικός ακέραιος '
                               f'αριθμός ή σταθερά', v.line)
                dims.append(size)
            kind = 'param' if v.name in unit.params else 'var'
            scope[v.name] = Symbol(v.name, kind, v.type, dims)
        for p in unit.params:
            if p not in scope and self.plus:
                scope[p] = Symbol(p, 'param', ANY, implicit=True)
            if p not in scope:
                self.error(f'η παράμετρος {p} πρέπει να δηλωθεί στις ΜΕΤΑΒΛΗΤΕΣ της {unit.name}', unit.line)
            if scope[p].kind == 'const':
                self.error(f'η παράμετρος {p} δεν μπορεί να είναι σταθερά', unit.line)
        if len(set(unit.params)) != len(unit.params):
            self.error(f'μια παράμετρος της {unit.name} γράφεται δύο φορές', unit.line)
        if unit.kind == 'function':
            scope[unit.name] = Symbol(unit.name, 'result', unit.return_type)
        return scope

    # ---- ΓΛΩΣΣΑ++: variables that are not declared ----

    def definitions(self, stmts):
        """(name, kind, payload) for every place a plain name gets a value."""
        for s in stmts:
            if isinstance(s, A.Assign) and isinstance(s.target, A.Name):
                yield s.target.id, 'assign', s.value
            elif isinstance(s, A.Read):
                for t in s.targets:
                    if isinstance(t, A.Name):
                        yield t.id, 'any', None
            elif isinstance(s, A.For):
                yield s.var, 'for', s
            elif isinstance(s, A.ForEach):
                for n in s.names:
                    yield n, 'any', None
            elif isinstance(s, A.CallProc):
                for a in s.args:
                    if isinstance(a, A.Name):
                        yield a.id, 'any', None
            for body in self.bodies(s):
                yield from self.definitions(body)

    @staticmethod
    def bodies(s):
        if isinstance(s, A.If):
            return [b for _, b in s.branches] + ([s.orelse] if s.orelse is not None else [])
        if isinstance(s, A.Select):
            return [b for _, b in s.cases] + ([s.orelse] if s.orelse is not None else [])
        if isinstance(s, (A.While, A.RepeatUntil, A.For, A.ForEach)):
            return [s.body]
        return []

    def implicit_variables(self, unit, scope):
        """Undeclared names that get a value become variables. Their type is the
        common type of every value they get, or ANY."""
        defs = [d for d in self.definitions(unit.body) if d[0] not in scope and d[0] not in self.globals]
        for name, _, _ in defs:
            if name not in scope:
                scope[name] = Symbol(name, 'var', ANY, implicit=True)
        names = {d[0] for d in defs}
        guessed = {n: None for n in names}
        for _ in range(3):
            for n in names:
                scope[n].type = guessed[n] or ANY
            new = {}
            for name, kind, payload in defs:
                try:
                    if kind == 'assign':
                        ty = self.expr(payload)
                    elif kind == 'for':
                        parts = [payload.start, payload.end] + ([payload.step] if payload.step else [])
                        tys = [self.expr(p) for p in parts]
                        ty = INT if all(t == INT for t in tys) else REAL if all(t in NUMERIC for t in tys) else ANY
                    else:
                        ty = ANY
                except SemanticGlossaError:
                    ty = ANY
                if isinstance(ty, tuple):
                    ty = ANY
                old = new.get(name)
                new[name] = ty if old is None else self.join(old, ty)
            if new == guessed:
                break
            guessed = new
        for n in names:
            scope[n].type = guessed[n] or ANY

    @staticmethod
    def join(a, b):
        if a == b:
            return a
        if a in NUMERIC and b in NUMERIC:
            return REAL
        return ANY

    def const_value(self, e):
        if isinstance(e, (A.Num, A.Str, A.Bool)):
            return e.value
        if isinstance(e, A.Name):
            s = self.scope.get(e.id)
            return s.value if s is not None and s.kind == 'const' else None
        if isinstance(e, A.Unary) and e.op in '-+':
            v = self.const_value(e.operand)
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                return -v if e.op == '-' else v
        return None

    # ---- statements ----

    def lookup(self, name, line):
        s = self.scope.get(name)
        if s is None:
            s = self.globals.get(name)
        if s is None and getattr(self.program, 'script', False) and self.unit is not self.program.main:
            s = self.scopes.get(self.program.main.name, {}).get(name)   # names of the script itself
        if s is None:
            if name in self.units:
                u = self.units[name]
                if u.kind == 'procedure':
                    self.error(f'η {name} είναι διαδικασία και καλείται με ΚΑΛΕΣΕ', line)
                if u.kind == 'program':
                    self.error(f'το {name} είναι το όνομα του προγράμματος', line)
                if self.plus:
                    return Symbol(name, 'function', ANY)   # ΓΛΩΣΣΑ++: a function as a value
                self.error(f'η συνάρτηση {name} καλείται με παρενθέσεις: {name}(...)', line)
            if self.plus and plus_builtin(name):
                return Symbol(name, 'builtin', ANY)     # a built-in function as a value: key = ΜΗΚΟΣ
            if self.plus:
                self.error(f'η μεταβλητή {name} δεν έχει δηλωθεί ούτε παίρνει τιμή', line)
            self.error(f'η μεταβλητή {name} δεν έχει δηλωθεί', line)
        return s

    def writable(self, target, line, why):
        """Check a target of <-, ΔΙΑΒΑΣΕ or ΓΙΑ and return its type."""
        if isinstance(target, (A.Attr, A.Subscript)):
            self.expr(target)
            return ANY
        s = self.lookup(target.name if isinstance(target, A.Index) else target.id, line)
        if s.kind == 'import':
            self.error(f'το {s.name} είναι βιβλιοθήκη και δεν αλλάζει τιμή', line)
        if s.kind == 'const':
            self.error(f'η {s.name} είναι σταθερά και δεν αλλάζει τιμή', line)
        if s.kind == 'result' and why != 'assign':
            self.error(f'στο όνομα της συνάρτησης {s.name} δίνεται τιμή μόνο με <-', line)
        if isinstance(target, A.Name) and s.dims:
            self.error(f'ο {s.name} είναι πίνακας: γράψτε ποιο στοιχείο, π.χ. {s.name}[1]', line)
        return self.expr(target)

    def condition(self, e, what):
        ty = self.expr(e)
        if ty not in (BOOL, ANY):
            self.error(f'η συνθήκη {what} πρέπει να είναι λογική έκφραση (π.χ. Χ > 0), '
                       f'όχι {describe(ty)}', e.line)

    def assignable(self, target_ty, value_ty):
        return (target_ty == value_ty or (target_ty == REAL and value_ty == INT)
                or ANY in (target_ty, value_ty))

    def statement(self, s):
        if isinstance(s, A.Assign):
            tt = self.writable(s.target, s.line, 'assign')
            vt = self.expr(s.value)
            if isinstance(vt, tuple):
                self.error('δεν εκχωρείται ολόκληρος πίνακας, μόνο στοιχεία του', s.line)
            if not self.assignable(tt, vt):
                name = s.target.name if isinstance(s.target, A.Index) else s.target.id
                self.error(f'δεν μπορεί να εκχωρηθεί {describe(vt)} τιμή στη {name}, '
                           f'που είναι {describe(tt)}', s.line)
        elif isinstance(s, A.Write):
            for item in s.items:
                if isinstance(self.expr(item), tuple):
                    self.error('το ΓΡΑΨΕ γράφει στοιχεία πίνακα, όχι ολόκληρο πίνακα', s.line)
        elif isinstance(s, A.Read):
            for t in s.targets:
                ty = self.writable(t, s.line, 'read')
                if ty == BOOL and not self.plus:
                    # As Ο Διερμηνευτής της ΓΛΩΣΣΑΣ: the book reads only numbers and texts.
                    self.error('το ΔΙΑΒΑΣΕ δεν διαβάζει λογικές μεταβλητές: διαβάστε έναν αριθμό '
                               'ή ένα κείμενο και δώστε τιμή στη λογική μεταβλητή με <-', s.line)
        elif isinstance(s, A.If):
            for cond, body in s.branches:
                self.condition(cond, 'του ΑΝ')
                for st in body:
                    self.statement(st)
            for st in s.orelse or []:
                self.statement(st)
        elif isinstance(s, A.Select):
            st_ty = self.expr(s.subject)
            if isinstance(st_ty, tuple):
                self.error('το ΕΠΙΛΕΞΕ δεν δέχεται ολόκληρο πίνακα', s.line)
            for items, body in s.cases:
                for item in items:
                    for e in (item.a, item.b):
                        if e is None:
                            continue
                        ty = self.expr(e)
                        if not (ty == st_ty or (ty in NUMERIC and st_ty in NUMERIC)):
                            self.error(f'η τιμή της ΠΕΡΙΠΤΩΣΗΣ είναι {describe(ty)} ενώ η έκφραση '
                                       f'του ΕΠΙΛΕΞΕ είναι {describe(st_ty)}', item.line)
                    if st_ty == BOOL and item.kind != 'value':
                        self.error('οι λογικές τιμές συγκρίνονται μόνο με = και <>', item.line)
                for st in body:
                    self.statement(st)
            for st in s.orelse or []:
                self.statement(st)
        elif isinstance(s, A.While):
            self.condition(s.cond, 'της ΟΣΟ')
            self.loop_body(s.body)
        elif isinstance(s, A.RepeatUntil):
            self.loop_body(s.body)
            self.condition(s.cond, 'της ΜΕΧΡΙΣ_ΟΤΟΥ')
        elif isinstance(s, A.ForEach):
            for n in s.names:
                self.writable(A.Name(s.line, n), s.line, 'for')
            it = self.expr(s.iterable)
            if it in (INT, REAL, BOOL):
                self.error('η ΓΙΑ_ΚΑΘΕ διατρέχει λίστα, κείμενο ή πίνακα, όχι αριθμό', s.line)
            self.loop_body(s.body)
        elif isinstance(s, (A.Break, A.Continue)):
            if not self.loops:
                word = 'ΔΙΑΚΟΠΗ' if isinstance(s, A.Break) else 'ΣΥΝΕΧΙΣΕ'
                self.error(f'η {word} γράφεται μέσα σε επανάληψη', s.line)
        elif isinstance(s, A.Return):
            if s.value is not None:
                ty = self.expr(s.value)
                rt = self.unit.return_type
                if not self.assignable(rt, ty):
                    self.error(f'η συνάρτηση {self.unit.name} επιστρέφει {describe(rt)} τιμή, '
                               f'όχι {describe(ty)}', s.line)
        elif isinstance(s, A.ExprStmt):
            self.expr(s.value)
        elif isinstance(s, A.For):
            vt = self.writable(A.Name(s.line, s.var), s.line, 'for')
            if vt not in NUMERIC + (ANY,):
                self.error(f'η μεταβλητή της ΓΙΑ πρέπει να είναι αριθμητική, η {s.var} είναι '
                           f'{describe(vt)}', s.line)
            for part, word in ((s.start, 'ΑΠΟ'), (s.end, 'ΜΕΧΡΙ'), (s.step, 'ΜΕ_ΒΗΜΑ')):
                if part is None:
                    continue
                ty = self.expr(part)
                if ty not in NUMERIC + (ANY,):
                    self.error(f'η τιμή μετά το {word} πρέπει να είναι αριθμός', s.line)
                if vt == INT and ty == REAL:
                    self.error(f'η {s.var} είναι ακέραια, άρα και η τιμή μετά το {word} πρέπει να '
                               f'είναι ακέραια', s.line)
            if s.step is not None and self.const_value(s.step) == 0:
                self.error('το βήμα της ΓΙΑ δεν μπορεί να είναι 0', s.line)
            self.loop_body(s.body)
        elif isinstance(s, A.CallProc):
            u = self.units.get(s.name)
            if u is None:
                self.error(f'δεν υπάρχει διαδικασία με όνομα {s.name}', s.line)
            if u.kind != 'procedure':
                self.error(f'το ΚΑΛΕΣΕ καλεί διαδικασίες, η {s.name} είναι '
                           f'{"συνάρτηση" if u.kind == "function" else "το πρόγραμμα"}', s.line)
            self.arguments(u, s.args, s.line)
        else:
            raise AssertionError(s)

    def loop_body(self, body):
        self.loops += 1
        for st in body:
            self.statement(st)
        self.loops -= 1

    def arguments(self, unit, args, line):
        if len(args) != len(unit.params):
            self.error(f'η {unit.name} έχει {len(unit.params)} παραμέτρους και δόθηκαν {len(args)}', line)
        scope = self.scopes[unit.name]
        for i, (arg, p) in enumerate(zip(args, unit.params), start=1):
            formal = scope[p].ty
            actual = self.expr(arg)
            if (isinstance(formal, tuple) or isinstance(actual, tuple)) and ANY not in (formal, actual):
                if formal != actual:
                    self.error(f'η {i}η παράμετρος της {unit.name} πρέπει να είναι {describe(formal)}, '
                               f'δόθηκε {describe(actual)}', line)
                if scope[p].dims != self.scope[arg.id].dims:
                    self.error(f'ο πίνακας {arg.id} δεν έχει το ίδιο μέγεθος με την παράμετρο {p} '
                               f'της {unit.name}', line)
            elif not self.assignable(formal, actual):
                self.error(f'η {i}η παράμετρος της {unit.name} πρέπει να είναι {describe(formal)}, '
                           f'δόθηκε {describe(actual)}', line)

    # ---- expressions ----

    def expr(self, e):
        e.ty = self._expr(e)
        return e.ty

    def _expr(self, e):
        if isinstance(e, A.Num):
            return REAL if isinstance(e.value, float) else INT
        if isinstance(e, A.Str):
            return STR
        if isinstance(e, A.Bool):
            return BOOL
        if isinstance(e, A.Name):
            return self.lookup(e.id, e.line).ty
        if isinstance(e, A.Index):
            s = self.lookup(e.name, e.line)
            if self.plus and not s.dims and s.type in (ANY, STR):
                for ix in e.indices:      # a list, dictionary, text or library object
                    self.expr(ix)
                e.passthrough = True
                return ANY
            if not s.dims:
                self.error(f'η {e.name} δεν είναι πίνακας', e.line)
            if len(e.indices) != len(s.dims):
                self.error(f'ο πίνακας {e.name} έχει {len(s.dims)} '
                           f'{"διάσταση" if len(s.dims) == 1 else "διαστάσεις"}, '
                           f'δόθηκαν {len(e.indices)} δείκτες', e.line)
            for ix in e.indices:
                if isinstance(ix, A.SliceItem):
                    self.error(f'τμήμα (α..β) παίρνουμε από λίστες και κείμενα, όχι από τον πίνακα {e.name}', e.line)
                if self.expr(ix) != INT:
                    self.error(f'ο δείκτης του πίνακα {e.name} πρέπει να είναι ακέραιος', e.line)
            return s.type
        if isinstance(e, A.NoneLit):
            return ANY
        if isinstance(e, A.SliceItem):
            for x in (e.lo, e.hi):
                if x is not None and self.expr(x) not in (INT, ANY):
                    self.error('τα άκρα ενός τμήματος (α..β) είναι ακέραιοι', e.line)
            return 'ΤΜΗΜΑ'
        if isinstance(e, (A.Attr, A.Subscript, A.CallExpr, A.ListLit, A.DictLit)):
            for x in self.children(e):
                self.expr(x)
            return ANY
        if isinstance(e, A.Call) and self.plus and e.func not in self.units and (
                (e.func in self.scope and self.scope[e.func].type == ANY and not self.scope[e.func].dims)
                or (e.func not in self.scope and (e.func in self.globals or plus_builtin(e.func)))):
            for x in e.args + [v for _, v in e.kwargs]:
                self.expr(x)
            return ANY
        if isinstance(e, A.Call) and e.kwargs:
            self.error(f'η {e.func} δεν δέχεται ονομαστικές παραμέτρους (όνομα = τιμή)', e.line)
        if isinstance(e, A.Call):
            key = builtin_key(e.func)
            if key is not None and e.func not in self.units and e.func not in self.scope:
                if len(e.args) != 1:
                    self.error(f'η {e.func} παίρνει μία τιμή', e.line)
                ty = self.expr(e.args[0])
                if ty not in NUMERIC + (ANY,):   # ΓΛΩΣΣΑ++: a value with no declared type may be a number
                    self.error(f'η {e.func} δέχεται αριθμό, όχι {describe(ty)}', e.line)
                return BUILTINS[key] or ty
            u = self.units.get(e.func)
            if u is None:
                if e.func in self.scope:
                    self.error(f'η {e.func} δεν είναι συνάρτηση (για στοιχείο πίνακα γράψτε '
                               f'{e.func}[...])', e.line)
                self.error(f'δεν υπάρχει συνάρτηση με όνομα {e.func}', e.line)
            if u.kind == 'procedure':
                self.error(f'η {e.func} είναι διαδικασία: καλείται με ΚΑΛΕΣΕ σε δική της γραμμή', e.line)
            if u.kind == 'program':
                self.error(f'το {e.func} είναι το όνομα του προγράμματος', e.line)
            self.arguments(u, e.args, e.line)
            return u.return_type
        if isinstance(e, A.Unary):
            ty = self.expr(e.operand)
            if ty == ANY:
                return BOOL if e.op == 'ΟΧΙ' else ANY
            if e.op == 'ΟΧΙ':
                if ty != BOOL:
                    self.error('το ΟΧΙ εφαρμόζεται σε λογική έκφραση', e.line)
                return BOOL
            if ty not in NUMERIC:
                self.error(f'το πρόσημο {e.op} εφαρμόζεται σε αριθμό', e.line)
            return ty
        if isinstance(e, A.Binary):
            lt, rt = self.expr(e.left), self.expr(e.right)
            if isinstance(lt, tuple) or isinstance(rt, tuple):
                self.error('οι πράξεις γίνονται με στοιχεία πίνακα, όχι με ολόκληρο πίνακα', e.line)
            op = e.op
            if op == 'ΣΤΟ':
                if rt in (INT, REAL, BOOL):
                    self.error(f'το ΣΤΟ ψάχνει μέσα σε λίστα, κείμενο ή λεξικό, όχι σε {describe(rt)} τιμή', e.line)
                if rt == STR and lt not in (STR, ANY):
                    self.error('μέσα σε κείμενο το ΣΤΟ ψάχνει κείμενο', e.line)
                return BOOL
            if ANY in (lt, rt):
                if op in ('=', '<>', '<', '>', '<=', '>=', 'ΚΑΙ', 'Η'):
                    return BOOL
                other = rt if lt == ANY else lt
                if op in ('DIV', 'MOD') and other not in (INT, ANY):
                    self.error(f'το {op} γίνεται μόνο με ακέραιους', e.line)
                return ANY
            if op in ('ΚΑΙ', 'Η'):
                if lt != BOOL or rt != BOOL:
                    word = 'ΚΑΙ' if op == 'ΚΑΙ' else 'Ή'
                    self.error(f'το {word} συνδέει λογικές εκφράσεις (συγκρίσεις), π.χ. '
                               f'Χ > 0 {word} Χ < 10', e.line)
                return BOOL
            if op in ('=', '<>', '<', '>', '<=', '>='):
                if lt in NUMERIC and rt in NUMERIC:
                    return BOOL
                if lt != rt:
                    self.error(f'δεν συγκρίνεται {describe(lt)} τιμή με {describe(rt)}', e.line)
                if lt == BOOL and op not in ('=', '<>'):
                    self.error('οι λογικές τιμές συγκρίνονται μόνο με = και <>', e.line)
                return BOOL
            if self.plus and op == '+' and lt == STR and rt == STR:
                return STR                               # ΓΛΩΣΣΑ++: joining texts
            if lt not in NUMERIC or rt not in NUMERIC:
                bad = lt if lt not in NUMERIC else rt
                self.error(f'η πράξη {op} γίνεται με αριθμούς, όχι με {describe(bad)} τιμή', e.line)
            if op in ('DIV', 'MOD'):
                if lt != INT or rt != INT:
                    self.error(f'το {op} γίνεται μόνο με ακέραιους', e.line)
                return INT
            if op in ('PDIV', 'PMOD'):
                return INT if lt == INT and rt == INT else REAL
            if op == '/':
                return REAL
            return INT if lt == INT and rt == INT else REAL
        raise AssertionError(e)


    @staticmethod
    def children(e):
        if isinstance(e, A.Attr):
            return [e.value]
        if isinstance(e, A.Subscript):
            return [e.value] + e.indices
        if isinstance(e, A.CallExpr):
            return [e.func] + e.args + [v for _, v in e.kwargs]
        if isinstance(e, A.ListLit):
            return list(e.items)
        if isinstance(e, A.DictLit):
            return [x for kv in e.items for x in kv]
        if isinstance(e, A.SliceItem):
            return [x for x in (e.lo, e.hi) if x is not None]
        return []


def plus_builtin(name):
    """ΓΛΩΣΣΑ++: a Greek built-in from names.yaml, or any Python built-in function."""
    import builtins
    from .names import builtin_python
    return builtin_python(name) is not None or callable(getattr(builtins, name, None))


def check(program):
    return Checker(program).check()
