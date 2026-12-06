"""Python → ΓΛΩΣΣΑ++.

Reads Python with Python's own `ast` module (comments with `tokenize`) and
builds a ΓΛΩΣΣΑ++ syntax tree, which `printer.to_glossa` writes out. It knows
the shapes that `to_python` writes, so ΓΛΩΣΣΑ → Python → ΓΛΩΣΣΑ++ gives the
program back; any other Python in the supported subset becomes plain
ΓΛΩΣΣΑ++. Anything else stops with a Greek message that names the feature.

With greek=True (the default) library names come back in Greek from the
dictionary (fit → ΕΚΠΑΙΔΕΥΣΕ, random → ΤΥΧΑΙΟ); with greek=False they stay
English.
"""

import ast as py
import io
import tokenize

from . import ast as A
from .errors import SyntaxGlossaError
from .names import builtin_greek, method_greek, module_greek
from .printer import to_glossa
from .to_python import RESERVED

PY_TYPES = {'int': 'ΑΚΕΡΑΙΑ', 'float': 'ΠΡΑΓΜΑΤΙΚΗ', 'str': 'ΧΑΡΑΚΤΗΡΑΣ', 'bool': 'ΛΟΓΙΚΗ'}
ANY = 'ΑΓΝΩΣΤΟΣ'
MATH_GREEK = {'sin': 'ΗΜ', 'cos': 'ΣΥΝ', 'tan': 'ΕΦ', 'sqrt': 'Τ_Ρ', 'log': 'ΛΟΓ', 'exp': 'Ε'}
RUNTIME = {'div', 'mod', 'πίνακας', 'λογική', 'διάβασε', 'μορφή', 'βήμα_ΓΙΑ'}
CMP = {py.Eq: '=', py.NotEq: '<>', py.Lt: '<', py.Gt: '>', py.LtE: '<=', py.GtE: '>='}
BIN = {py.Add: '+', py.Sub: '-', py.Mult: '*', py.Div: '/', py.Pow: '^', py.FloorDiv: 'PDIV', py.Mod: 'PMOD'}
UNSUPPORTED = {
    py.ClassDef: 'κλάση (class)', py.Try: 'try', py.With: 'with', py.AsyncFunctionDef: 'async',
    py.AugAssign: 'x += ... (γράψτε x <- x + ...)', py.Global: 'global', py.Nonlocal: 'nonlocal',
    py.Assert: 'assert', py.Raise: 'raise', py.Delete: 'del', py.ListComp: 'σύντομη λίστα (comprehension)',
    py.DictComp: 'σύντομο λεξικό (comprehension)', py.SetComp: 'σύνολο (comprehension)',
    py.GeneratorExp: 'generator', py.Lambda: 'lambda', py.JoinedStr: 'f-string', py.Tuple: 'πλειάδα (tuple)',
    py.Set: 'σύνολο (set)', py.Slice: 'κομμάτι λίστας (slice)', py.IfExp: 'α if συνθήκη else β',
    py.Starred: '*', py.Yield: 'yield', py.Await: 'await', py.NamedExpr: ':=',
}


class FromPythonError(SyntaxGlossaError):
    kind = 'Μετάφραση από Python'


def unescape(name):
    """Undo the `_` that to_python adds to names that are Python words."""
    return name[:-1] if name.endswith('_') and name[:-1] in RESERVED else name


def python_comments(source):
    out = []
    lines = source.split('\n')
    try:
        for tok in tokenize.generate_tokens(io.StringIO(source).readline):
            if tok.type == tokenize.COMMENT:
                line, col = tok.start
                whole = lines[line - 1][:col].strip() == ''
                out.append((line, tok.string[1:], whole))
    except tokenize.TokenError:
        pass
    return out


def int_literal(node):
    if isinstance(node, py.Constant) and type(node.value) is int:
        return node.value
    if isinstance(node, py.UnaryOp) and isinstance(node.op, py.USub):
        v = int_literal(node.operand)
        return None if v is None else -v
    return None


def returned_names(node):
    """The names a `return` gives back, if it is a name or a tuple of names."""
    v = node.value
    if isinstance(v, py.Name):
        return [v.id]
    if isinstance(v, py.Tuple) and v.elts and all(isinstance(e, py.Name) for e in v.elts):
        return [e.id for e in v.elts]
    return None


def walk_stmts(stmts):
    for s in stmts:
        yield s
        for field in ('body', 'orelse'):
            yield from walk_stmts(getattr(s, field, []) or [])
        if isinstance(s, py.Match):
            for c in s.cases:
                yield from walk_stmts(c.body)


class Unit:
    """What the converter knows about one function while converting it."""

    def __init__(self, fn, kind):
        self.fn = fn
        self.kind = kind            # program, function, procedure, script
        self.name = unescape(fn.name) if fn is not None else ''
        self.outs = []              # names a procedure gives back
        self.types = {}             # declared name → type
        self.arrays = {}            # declared array → number of dimensions
        self.result = None          # Python name of a function's result variable
        self.tails = set()          # id() of returns that become `όνομα <- τιμή`
        self.typed = False


class Converter:
    def __init__(self, source, greek=True):
        self.source = source
        self.src_lines = source.split('\n')
        self.greek = greek
        try:
            self.tree = py.parse(source)
        except SyntaxError as e:
            raise FromPythonError(f'η Python έχει συντακτικό λάθος: {e.msg}', e.lineno) from None
        unround_comparisons(self.tree)
        separate_case_twins(self.tree)
        if greek:
            greek_variable_names(self.tree)
        self.renames = {}           # Python name bound by an import → ΓΛΩΣΣΑ++ name
        self.base = 1
        self.math_glossa = False

    def error(self, message, node):
        raise FromPythonError(message, getattr(node, 'lineno', None))

    def unsupported(self, node):
        what = UNSUPPORTED.get(type(node), type(node).__name__)
        self.error(f'το «{what}» της Python δεν έχει ακόμα αντίστοιχο στη ΓΛΩΣΣΑ++', node)

    # ---- the module ----

    def convert(self):
        body = list(self.tree.body)
        math_attrs = {n.attr for n in py.walk(self.tree)
                      if isinstance(n, py.Attribute) and isinstance(n.value, py.Name) and n.value.id == 'math'}
        imports_math = any(isinstance(s, py.Import) and any(a.name == 'math' and a.asname is None for a in s.names)
                           for s in body)
        # math stands for ΓΛΩΣΣΑ's own functions when only they use it: sqrt, log, exp,
        # and sin, cos, tan of math.radians(...) (ΓΛΩΣΣΑ's angles are in degrees).
        trig_ok = all(
            isinstance(n.args[0], py.Call) and isinstance(n.args[0].func, py.Attribute)
            and n.args[0].func.attr == 'radians' and len(n.args) == 1
            for n in py.walk(self.tree)
            if isinstance(n, py.Call) and isinstance(n.func, py.Attribute) and isinstance(n.func.value, py.Name)
            and n.func.value.id == 'math' and n.func.attr in ('sin', 'cos', 'tan') and n.args)
        radians_ok = all(
            any(isinstance(p, py.Call) and isinstance(p.func, py.Attribute) and p.func.attr in ('sin', 'cos', 'tan')
                and p.args and p.args[0] is n for p in py.walk(self.tree))
            for n in py.walk(self.tree)
            if isinstance(n, py.Call) and isinstance(n.func, py.Attribute) and isinstance(n.func.value, py.Name)
            and n.func.value.id == 'math' and n.func.attr == 'radians')
        self.math_glossa = imports_math and math_attrs <= set(MATH_GREEK) | {'radians'} and trig_ok and radians_ok
        if any(isinstance(n, py.keyword) and n.arg == 'βάση' and int_literal(n.value) == 0
               for n in py.walk(self.tree)):
            self.base = 0

        imports = []
        k = 0
        while k < len(body) and isinstance(body[k], (py.Import, py.ImportFrom)):
            imports += self.import_(body[k])
            k += 1
        rest = body[k:]
        for s in rest:
            if isinstance(s, (py.Import, py.ImportFrom)):
                self.error('οι εντολές import γράφονται στην αρχή', s)

        guard = rest[-1] if rest and self.is_main_guard(rest[-1]) else None
        defs = {s.name: s for s in rest if isinstance(s, py.FunctionDef)}
        main_name = guard.body[0].value.func.id if guard else None
        # The helpers that standalone Python writes into the file are not the student's.
        rest = [s for s in rest if not (isinstance(s, py.FunctionDef) and s.name in RUNTIME)]
        others = [s for s in rest if not isinstance(s, py.FunctionDef) and s is not guard]
        program_mode = (guard is not None and main_name in defs and not defs[main_name].args.args
                        and not others)
        self.program_mode = program_mode
        self.defs = {n: d for n, d in defs.items() if n not in RUNTIME}
        self.calls = self.call_sites()
        self.units = {}
        for name, fn in self.defs.items():
            kind = 'program' if program_mode and name == main_name else self.classify(fn)
            self.units[name] = Unit(fn, kind)

        if program_mode:
            main = self.unit(self.units[main_name])
            subs = [self.unit(self.units[s.name]) for s in rest
                    if isinstance(s, py.FunctionDef) and s.name != main_name]
            program = A.Program(main.line, main, subs, imports, self.base, True)
            program.script = False
        else:
            if guard is not None:
                self.error("το if __name__ == '__main__' γίνεται ΠΡΟΓΡΑΜΜΑ μόνο όταν όλος ο κώδικας είναι "
                           "μέσα σε συναρτήσεις", guard)
            script = Unit(None, 'script')
            self.cur = script
            items, stmts = [], []
            for s in rest:
                if isinstance(s, py.FunctionDef):
                    items.append(('unit', self.unit(self.units[s.name])))
                    self.cur = script
                else:
                    converted = self.stmts([s])
                    stmts += converted
                    items += [('stmt', x) for x in converted]
            line = rest[0].lineno if rest else 1
            main = A.Unit(line, 'script', '', [], None, [], [], stmts)
            program = A.Program(line, main, [u for kind, u in items if kind == 'unit'], imports, self.base, True)
            program.script = True
            program.items = items
        self.fill_array_params(program)
        program.comments = python_comments(self.source)
        return program

    @staticmethod
    def is_main_guard(s):
        if not (isinstance(s, py.If) and not s.orelse and len(s.body) == 1):
            return False
        t = s.test
        ok = (isinstance(t, py.Compare) and isinstance(t.left, py.Name) and t.left.id == '__name__'
              and len(t.ops) == 1 and isinstance(t.ops[0], py.Eq)
              and isinstance(t.comparators[0], py.Constant) and t.comparators[0].value == '__main__')
        b = s.body[0]
        return ok and isinstance(b, py.Expr) and isinstance(b.value, py.Call) \
            and isinstance(b.value.func, py.Name) and not b.value.args and not b.value.keywords

    def import_(self, s):
        if isinstance(s, py.ImportFrom):
            if s.module in ('glossapp.runtime', 'typing') or s.level:
                return []
            module = self.module_name(s.module)
            names = []
            for a in s.names:
                if a.name == '*':
                    self.error('το from ... import * δεν έχει αντίστοιχο', s)
                greek = method_greek(a.name) if self.greek else a.name
                if a.asname is None and greek != a.name:
                    self.renames[a.name] = greek
                names.append((greek, a.asname))
            return [A.Import(s.lineno, module, names)]
        out = []
        for a in s.names:
            if a.name == 'math' and a.asname is None and self.math_glossa:
                continue
            module = self.module_name(a.name)
            if a.asname is None and module != a.name and '.' not in a.name:
                self.renames[a.name] = module
            out.append(A.Import(s.lineno, module, [], a.asname))
        return out

    def module_name(self, name):
        return module_greek(name) if self.greek else name

    # ---- functions ----

    def call_sites(self):
        """For each function: how many calls in all, and how many are whole statements."""
        total, stmt = {}, {}
        for n in py.walk(self.tree):
            if isinstance(n, py.Call) and isinstance(n.func, py.Name):
                total[n.func.id] = total.get(n.func.id, 0) + 1
            if isinstance(n, py.Expr) and isinstance(n.value, py.Call) and isinstance(n.value.func, py.Name):
                stmt[n.value.func.id] = stmt.get(n.value.func.id, 0) + 1
            if isinstance(n, py.Assign) and isinstance(n.value, py.Call) and isinstance(n.value.func, py.Name):
                stmt[n.value.func.id] = stmt.get(n.value.func.id, 0) + 1
        return total, stmt

    def classify(self, fn):
        if fn.returns is not None:
            return 'function'
        returns = [s for s in walk_stmts(fn.body) if isinstance(s, py.Return)]
        valued = [r for r in returns if r.value is not None]
        if not valued:
            return 'procedure'
        names = [returned_names(r) for r in valued]
        last = fn.body[-1]
        total, stmt = self.calls
        only_statements = total.get(fn.name, 0) == stmt.get(fn.name, 0)
        if (all(n is not None and n == names[0] for n in names) and isinstance(last, py.Return)
                and returned_names(last) == names[0] and only_statements):
            return 'procedure'
        return 'function'

    def unit(self, u):
        fn = u.fn
        self.cur = u
        args = fn.args
        if args.vararg or args.kwarg or args.kwonlyargs or args.defaults or args.posonlyargs:
            self.error('οι παράμετροι με προεπιλογή, *args ή **kwargs δεν έχουν ακόμα αντίστοιχο', fn)
        if fn.decorator_list:
            self.error('οι διακοσμητές (@) δεν έχουν αντίστοιχο', fn)
        params = [unescape(a.arg) for a in args.args]
        vars_, consts = [], []
        for a in args.args:
            if a.annotation is not None:
                ty, ndims = self.annotation(a.annotation, a)
                name = unescape(a.arg)
                u.types[name] = ty
                if ndims:
                    u.arrays[name] = ndims
                vars_.append(A.VarDecl(a.lineno, name, ty, [None] * ndims))
        body = list(fn.body)
        if body and isinstance(body[0], py.Expr) and isinstance(body[0].value, py.Constant) \
                and isinstance(body[0].value.value, str):
            self.error('οι συμβολοσειρές τεκμηρίωσης (docstrings) δεν έχουν ακόμα αντίστοιχο', body[0])
        return_type = None
        if u.kind == 'function':
            if fn.returns is not None:
                return_type, _ = self.annotation(fn.returns, fn)
                u.typed = True
            else:
                return_type = ANY
        # Leading declarations: x: int, Α: list[int] = πίνακας(5), Ν: Final = 5
        while body and isinstance(body[0], py.AnnAssign) and isinstance(body[0].target, py.Name):
            s = body.pop(0)
            name = unescape(s.target.id)
            if u.kind == 'function' and s.value is None and name in (u.name, u.name + '_') \
                    or (u.kind == 'function' and s.target.id in (fn.name, fn.name + '_')):
                u.result = s.target.id
                continue
            if isinstance(s.annotation, py.Name) and s.annotation.id == 'Final':
                consts.append(A.ConstDecl(s.lineno, name, self.expr(s.value)))
                continue
            ty, ndims = self.annotation(s.annotation, s)
            dims = []
            if ndims:
                dims = self.array_sizes(s.value, ndims, s)
                u.arrays[name] = ndims
            elif s.value is not None:
                self.error('μια δήλωση με τιμή γράφεται σε ΓΛΩΣΣΑ++ ως δύο εντολές', s)
            u.types[name] = ty
            vars_.append(A.VarDecl(s.lineno, name, ty, dims))
        if u.kind == 'procedure':
            last = body[-1] if body else None
            if isinstance(last, py.Return) and last.value is not None:
                u.outs = returned_names(last)
                body.pop()
            params += [unescape(o) for o in u.outs if unescape(o) not in params]
        if u.kind == 'function':
            if u.result is not None:
                if body and isinstance(body[-1], py.Return) and isinstance(body[-1].value, py.Name) \
                        and body[-1].value.id == u.result:
                    body.pop()
            elif u.typed:
                tails = []
                if self.tail_returns(body, tails):
                    u.tails = {id(r) for r in tails}
        stmts = self.stmts(body)
        end = getattr(fn, 'end_lineno', fn.lineno)
        return A.Unit(fn.lineno, u.kind, u.name, params, return_type, consts, vars_, stmts, end_line=end)

    def tail_returns(self, body, out):
        if not body:
            return False
        last = body[-1]
        if isinstance(last, py.Return) and last.value is not None:
            out.append(last)
            return True
        if isinstance(last, py.If) and last.orelse:
            return self.tail_returns(last.body, out) and self.tail_returns(last.orelse, out)
        if isinstance(last, py.Match) and any(self.is_wildcard(c) for c in last.cases):
            return all(self.tail_returns(c.body, out) for c in last.cases)
        return False

    def annotation(self, node, where):
        """Python annotation → (ΓΛΩΣΣΑ type, number of array dimensions)."""
        ndims = 0
        while isinstance(node, py.Subscript) and isinstance(node.value, py.Name) and node.value.id == 'list':
            ndims += 1
            node = node.slice
        if isinstance(node, py.Name) and node.id in PY_TYPES:
            return PY_TYPES[node.id], ndims
        self.error(f'ο τύπος «{py.unparse(node)}» δεν έχει αντίστοιχο στη ΓΛΩΣΣΑ++', where)

    def array_sizes(self, value, ndims, where):
        # πίνακας(3, 4) or, from standalone Python, [None] * 4 / [[None] * 4 for _ in range(3)]
        if isinstance(value, py.Call) and isinstance(value.func, py.Name) and value.func.id == 'πίνακας':
            return [self.expr(a) for a in value.args]
        sizes = []
        node = value
        while isinstance(node, py.ListComp) and len(node.generators) == 1:
            it = node.generators[0].iter
            if not (isinstance(it, py.Call) and isinstance(it.func, py.Name) and it.func.id == 'range'
                    and len(it.args) == 1):
                break
            sizes.append(self.expr(it.args[0]))
            node = node.elt
        if isinstance(node, py.BinOp) and isinstance(node.op, py.Mult) and isinstance(node.left, py.List) \
                and len(node.left.elts) == 1 and isinstance(node.left.elts[0], py.Constant) \
                and node.left.elts[0].value is None:
            sizes.append(self.expr(node.right))
        if len(sizes) != ndims:
            self.error('δεν βρέθηκε το μέγεθος του πίνακα', where)
        return sizes

    def fill_array_params(self, program):
        """Array parameters carry no size in Python: take it from a call of the subprogram."""
        units = [program.main] + program.subprograms
        decls = {u.name: {v.name: v for v in u.vars} for u in units}
        calls = []
        for u in units:
            for s in all_statements(u.body):
                if isinstance(s, A.CallProc):
                    calls.append((u.name, s.name, s.args))
                for e in exprs(s):
                    for x in sub_exprs(e):
                        if isinstance(x, A.Call):
                            calls.append((u.name, x.func, x.args))
        for u in units:
            for k, p in enumerate(u.params):
                d = decls[u.name].get(p)
                if d is None or not d.dims or all(x is not None for x in d.dims):
                    continue
                for caller, callee, args in calls:
                    if callee == u.name and k < len(args) and isinstance(args[k], A.Name):
                        cd = decls[caller].get(args[k].id)
                        if cd is not None and len(cd.dims) == len(d.dims):
                            d.dims = list(cd.dims)
                            break
                else:
                    d.dims = [A.Num(d.line, 1) if x is None else x for x in d.dims]

    # ---- statements ----

    def stmts(self, body, loop=None):
        out = []
        k = 0
        while k < len(body):
            s = body[k]
            # A ΣΥΝΕΧΙΣΕ written as "step (or test) then continue" in loops shaped as while
            if loop and k + len(loop) < len(body) and isinstance(body[k + len(loop)], py.Continue) \
                    and [py.dump(x) for x in body[k:k + len(loop)]] == loop:
                out.append(A.Continue(s.lineno))
                k += len(loop) + 1
                continue
            used, node = self.pattern(body, k, loop)
            if used:
                if node is not None:
                    out.append(node)
                k += used
                continue
            node = self.stmt(s, loop)
            if node is not None:
                out.append(node)
            k += 1
        return out

    def pattern(self, body, k, loop):
        """ΓΙΑ written as while, and ΕΠΙΛΕΞΕ on a computed value: several Python statements."""
        s = body[k]
        # ΕΠΙΛΕΞΕ: επιλογή = τιμή; match επιλογή: ...
        if isinstance(s, py.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], py.Name) \
                and s.targets[0].id.startswith('επιλογή') and k + 1 < len(body) \
                and isinstance(body[k + 1], py.Match) and isinstance(body[k + 1].subject, py.Name) \
                and body[k + 1].subject.id == s.targets[0].id:
            return 2, self.select(body[k + 1], self.expr(s.value), s.lineno)
        # ΓΙΑ: [v_τέλος = ...] [v_βήμα = ...] v = αρχή; while v <= τέλος: ...; v += βήμα
        temps = {}
        j = k
        while j < len(body) and isinstance(body[j], py.Assign) and len(body[j].targets) == 1 \
                and isinstance(body[j].targets[0], py.Name) \
                and ('_τέλος' in body[j].targets[0].id or '_βήμα' in body[j].targets[0].id):
            temps[body[j].targets[0].id] = body[j].value
            j += 1
        if not (j + 1 < len(body) and isinstance(body[j], py.Assign) and len(body[j].targets) == 1
                and isinstance(body[j].targets[0], py.Name) and isinstance(body[j + 1], py.While)):
            return 0, None
        var = body[j].targets[0].id
        loop_node = body[j + 1]
        if loop_node.orelse or not loop_node.body:
            return 0, None
        inc = loop_node.body[-1]
        if not (isinstance(inc, py.AugAssign) and isinstance(inc.target, py.Name) and inc.target.id == var
                and isinstance(inc.op, (py.Add, py.Sub))):
            return 0, None
        test = loop_node.test
        end = step = None

        def bound(node, op):
            if isinstance(node, py.Compare) and isinstance(node.left, py.Name) and node.left.id == var \
                    and len(node.ops) == 1 and isinstance(node.ops[0], op):
                return node.comparators[0]
            return None

        def end_of(node):
            if isinstance(node, py.Name) and node.id in temps:
                return self.expr(temps[node.id])
            return self.expr(node)

        k_step = int_literal(inc.value)
        if isinstance(test, py.IfExp):
            e1, e2 = bound(test.body, py.LtE), bound(test.orelse, py.GtE)
            if e1 is None or e2 is None or py.dump(e1) != py.dump(e2) or not isinstance(inc.op, py.Add):
                return 0, None
            end = end_of(e1)
            sv = inc.value
            if isinstance(sv, py.Name) and sv.id in temps:
                raw = temps[sv.id]
                if isinstance(raw, py.Call) and isinstance(raw.func, py.Name) and raw.func.id == 'βήμα_ΓΙΑ' \
                        and len(raw.args) == 1:
                    raw = raw.args[0]
                step = self.expr(raw)
            else:
                step = self.expr(sv)
        else:
            if isinstance(inc.op, py.Add):
                e = bound(test, py.LtE)
                if e is None or k_step is None or k_step <= 0:
                    return 0, None
                step = None if k_step == 1 else A.Num(inc.lineno, k_step)
            else:
                e = bound(test, py.GtE)
                if e is None or k_step is None or k_step <= 0:
                    return 0, None
                step = A.Unary(inc.lineno, '-', A.Num(inc.lineno, k_step))
            end = end_of(e)
        start = self.expr(body[j].value)
        body_stmts = self.stmts(loop_node.body[:-1], loop=[py.dump(inc)])
        return j + 2 - k, A.For(body[k].lineno, unescape(var), start, end, step, body_stmts)

    def stmt(self, s, loop):
        if isinstance(s, py.Pass):
            return None
        if isinstance(s, py.Assign):
            return self.assign(s)
        if isinstance(s, py.Expr):
            v = s.value
            if isinstance(v, py.Call) and isinstance(v.func, py.Name) and v.func.id == 'print' \
                    and not v.keywords and not any(isinstance(a, py.Starred) for a in v.args):
                return A.Write(s.lineno, [self.expr(self.unformat(a)) for a in v.args])
            if isinstance(v, py.Call) and isinstance(v.func, py.Name) and v.func.id == 'print' \
                    and self.plain_write(v):
                return A.Write(s.lineno, [self.expr(self.unformat(a)) for a in v.args
                                          if not self.added_space(a)])
            if isinstance(v, py.Call) and isinstance(v.func, py.Name) and v.func.id in self.units \
                    and self.units[v.func.id].kind == 'procedure':
                return self.call_proc(v, [], s)
            if isinstance(v, py.Call):
                return A.ExprStmt(s.lineno, self.expr(v))
            self.error('μια τιμή μόνη της δεν είναι εντολή', s)
        if isinstance(s, py.If):
            return self.if_(s)
        if isinstance(s, py.For):
            return self.for_(s)
        if isinstance(s, py.While):
            return self.while_(s)
        if isinstance(s, py.Match):
            if not isinstance(s.subject, py.Name):
                self.error('το match γίνεται εδώ μόνο πάνω σε μεταβλητή', s)
            return self.select(s, self.expr(s.subject), s.lineno)
        if isinstance(s, py.Break):
            return A.Break(s.lineno)
        if isinstance(s, py.Continue):
            return A.Continue(s.lineno)
        if isinstance(s, py.Return):
            u = self.cur
            if u.kind in ('program', 'script'):
                self.error('το return γράφεται μόνο μέσα σε συνάρτηση', s)
            if u.kind == 'procedure':
                return A.Return(s.lineno, None)
            if s.value is None:
                self.error('μια συνάρτηση επιστρέφει πάντα τιμή', s)
            if id(s) in u.tails:
                return A.Assign(s.lineno, A.Name(s.lineno, u.name), self.expr(s.value))
            return A.Return(s.lineno, self.expr(s.value))
        if isinstance(s, py.AnnAssign):
            self.error('οι δηλώσεις (x: int) γράφονται στην αρχή της συνάρτησης', s)
        if isinstance(s, py.FunctionDef):
            self.error('μια συνάρτηση μέσα σε συνάρτηση δεν έχει αντίστοιχο', s)
        if isinstance(s, (py.Import, py.ImportFrom)):
            self.error('οι εντολές import γράφονται στην αρχή', s)
        self.unsupported(s)

    @staticmethod
    def plain_write(v):
        """print(..., sep='') is how a ΓΡΑΨΕ of plain ΓΛΩΣΣΑ is translated."""
        return len(v.keywords) == 1 and v.keywords[0].arg == 'sep' \
            and isinstance(v.keywords[0].value, py.Constant) and v.keywords[0].value.value == '' \
            and not any(isinstance(a, py.Starred) for a in v.args)

    def added_space(self, a):
        """The " " that the translator puts between two numbers in a ΓΡΑΨΕ."""
        return isinstance(a, py.Constant) and a.value == ' ' \
            and py.get_source_segment(self.source, a) == '" "'

    @staticmethod
    def unformat(a):
        """μορφή(x) inside print is how ΓΡΑΨΕ shows reals and logical values: just x."""
        if isinstance(a, py.Call) and isinstance(a.func, py.Name) and a.func.id == 'μορφή' \
                and len(a.args) == 1 and not a.keywords:
            return a.args[0]
        return a

    def target_type(self, t):
        if isinstance(t, py.Name):
            return self.cur.types.get(unescape(t.id), ANY)
        if isinstance(t, py.Subscript):
            base = t
            while isinstance(base, py.Subscript):
                base = base.value
            if isinstance(base, py.Name):
                return self.cur.types.get(unescape(base.id), ANY)
        return ANY

    @staticmethod
    def read_kind(v):
        """The ΓΛΩΣΣΑ type a Python read gives, or None if v is not a read."""
        if isinstance(v, py.Call) and isinstance(v.func, py.Name) and not v.keywords:
            f = v.func.id
            if f == 'input' and not v.args:
                return 'ΧΑΡΑΚΤΗΡΑΣ'
            if f == 'διάβασε' and not v.args:
                return ANY
            if f in ('int', 'float', 'λογική') and len(v.args) == 1:
                a = v.args[0]
                if isinstance(a, py.Call) and isinstance(a.func, py.Name) and a.func.id == 'input' and not a.args:
                    return {'int': 'ΑΚΕΡΑΙΑ', 'float': 'ΠΡΑΓΜΑΤΙΚΗ', 'λογική': 'ΛΟΓΙΚΗ'}[f]
        return None

    def assign(self, s):
        if len(s.targets) != 1:
            self.error('η πολλαπλή εκχώρηση (a = b = ...) δεν έχει αντίστοιχο', s)
        t, v = s.targets[0], s.value
        targets = t.elts if isinstance(t, py.Tuple) else [t]
        values = v.elts if isinstance(v, py.Tuple) and isinstance(t, py.Tuple) else [v]
        # ΔΙΑΒΑΣΕ: x = int(input()), or several at once
        if len(targets) == len(values):
            kinds = [self.read_kind(x) for x in values]
            if all(kd is not None for kd in kinds) and all(
                    kd == self.target_type(tt) or (kd == ANY and self.target_type(tt) == ANY)
                    for kd, tt in zip(kinds, targets)):
                return A.Read(s.lineno, [self.target(tt) for tt in targets])
        # ΚΑΛΕΣΕ of a procedure that gives values back
        if isinstance(v, py.Call) and isinstance(v.func, py.Name) and v.func.id in self.units \
                and self.units[v.func.id].kind == 'procedure':
            return self.call_proc(v, targets, s)
        if isinstance(t, py.Tuple):
            self.unsupported(t)
        if isinstance(t, py.Name) and self.cur.kind == 'function' and t.id == self.cur.result:
            return A.Assign(s.lineno, A.Name(s.lineno, self.cur.name), self.expr(v))
        return A.Assign(s.lineno, self.target(t), self.expr(v))

    def target(self, t):
        if isinstance(t, py.Name):
            return A.Name(t.lineno, self.name(t.id))
        if isinstance(t, (py.Subscript, py.Attribute)):
            return self.expr(t)
        self.unsupported(t)

    def call_proc(self, call, targets, s):
        unit = self.units[call.func.id]
        if call.keywords:
            self.error('μια ΔΙΑΔΙΚΑΣΙΑ δεν δέχεται ονομαστικές παραμέτρους', s)
        fn = unit.fn
        ins = [unescape(a.arg) for a in fn.args.args]
        outs = [unescape(o) for o in self.proc_outs(unit)]
        params = ins + [o for o in outs if o not in ins]
        if len(call.args) != len(ins) or len(targets) != len(outs):
            self.error(f'η κλήση της {unit.name} δεν ταιριάζει με τις παραμέτρους της', s)
        args = [None] * len(params)
        for k, a in enumerate(call.args):
            args[k] = self.expr(a)
        for o, tt in zip(outs, targets):
            if isinstance(tt, py.Name) and tt.id == '_':
                self.error(f'η {unit.name} δίνει πίσω τιμή που δεν κρατιέται πουθενά', s)
            args[params.index(o)] = self.target(tt)
        return A.CallProc(s.lineno, unit.name, args)

    @staticmethod
    def proc_outs(unit):
        if unit.outs:
            return unit.outs
        last = unit.fn.body[-1] if unit.fn.body else None
        if isinstance(last, py.Return) and last.value is not None:
            return returned_names(last) or []
        return []

    def if_(self, s):
        branches = [(self.expr(s.test), self.stmts(s.body))]
        node = s
        orelse = None
        while True:
            o = node.orelse
            if len(o) == 1 and isinstance(o[0], py.If) and \
                    self.src_lines[o[0].lineno - 1].lstrip().startswith('elif'):
                node = o[0]
                branches.append((self.expr(node.test), self.stmts(node.body)))
                continue
            if o:
                orelse = self.stmts(o)
            break
        return A.If(s.lineno, branches, orelse)

    def for_(self, s):
        if s.orelse:
            self.error('το for ... else δεν έχει αντίστοιχο', s)
        if isinstance(s.target, py.Tuple) and s.target.elts and all(isinstance(x, py.Name) for x in s.target.elts):
            names = [unescape(x.id) for x in s.target.elts]
            return A.ForEach(s.lineno, names[0], self.expr(s.iter), self.stmts(s.body), names[1:])
        if not isinstance(s.target, py.Name):
            self.error('η μεταβλητή του for πρέπει να είναι ένα όνομα', s)
        var = s.target.id
        it = s.iter
        if isinstance(it, py.Call) and isinstance(it.func, py.Name) and it.func.id == 'range' \
                and not it.keywords and 1 <= len(it.args) <= 3 and not self.read_outside(s):
            a = it.args
            step_val = 1 if len(a) < 3 else int_literal(a[2])
            if step_val is not None and step_val != 0:
                k = 1 if step_val > 0 else -1
                if len(a) == 1:
                    start, end = A.Num(s.lineno, 0), self.unplus(a[0], 1)
                else:
                    start, end = self.expr(a[0]), self.unplus(a[1], k)
                step = self.expr(a[2]) if len(a) == 3 else None
                return A.For(s.lineno, unescape(var), start, end, step, self.stmts(s.body))
        return A.ForEach(s.lineno, unescape(var), self.expr(it), self.stmts(s.body))

    def read_outside(self, loop):
        """Is the for variable read anywhere in the function outside this loop?"""
        scope = self.cur.fn.body if self.cur.fn is not None else self.tree.body
        inside = {id(n) for n in py.walk(loop)}
        for stmt in scope:
            for n in py.walk(stmt):
                if isinstance(n, py.Name) and n.id == loop.target.id and isinstance(n.ctx, py.Load) \
                        and id(n) not in inside:
                    return True
        return False

    def while_(self, s):
        if s.orelse:
            self.error('το while ... else δεν έχει αντίστοιχο', s)
        last = s.body[-1] if s.body else None
        if isinstance(s.test, py.Constant) and s.test.value is True and isinstance(last, py.If) \
                and not last.orelse and len(last.body) == 1 and isinstance(last.body[0], py.Break):
            return A.RepeatUntil(s.lineno, self.stmts(s.body[:-1], loop=[py.dump(last)]),
                                 self.expr(last.test), last.lineno)
        return A.While(s.lineno, self.expr(s.test), self.stmts(s.body))

    @staticmethod
    def is_wildcard(case):
        p = case.pattern
        return isinstance(p, py.MatchAs) and p.pattern is None and p.name is None and case.guard is None

    def select(self, s, subject, line):
        subj = s.subject.id
        cases, orelse = [], None
        for c in s.cases:
            if self.is_wildcard(c):
                orelse = self.stmts(c.body)
                continue
            items = []
            p = c.pattern
            cl = p.lineno
            if isinstance(p, py.MatchAs) and p.pattern is None and p.name is None and c.guard is not None:
                parts = c.guard.values if isinstance(c.guard, py.BoolOp) and isinstance(c.guard.op, py.Or) \
                    else [c.guard]
                for part in parts:
                    items.append(self.case_item(part, subj, cl))
            else:
                pats = p.patterns if isinstance(p, py.MatchOr) else [p]
                for q in pats:
                    if isinstance(q, py.MatchValue):
                        items.append(A.CaseItem(cl, 'value', self.expr(q.value)))
                    elif isinstance(q, py.MatchSingleton) and isinstance(q.value, bool):
                        items.append(A.CaseItem(cl, 'value', A.Bool(cl, q.value)))
                    else:
                        self.error('αυτή η μορφή του case δεν έχει αντίστοιχο στο ΕΠΙΛΕΞΕ', c.pattern)
            cases.append((items, self.stmts(c.body)))
        return A.Select(line, subject, cases, orelse)

    def case_item(self, part, subj, line):
        if isinstance(part, py.Compare):
            ops, comps = part.ops, part.comparators
            if len(ops) == 2 and all(isinstance(o, py.LtE) for o in ops) and isinstance(comps[0], py.Name) \
                    and comps[0].id == subj:
                return A.CaseItem(line, 'range', self.expr(part.left), self.expr(comps[1]))
            if len(ops) == 1 and isinstance(part.left, py.Name) and part.left.id == subj:
                op = CMP.get(type(ops[0]))
                if op == '=':
                    return A.CaseItem(line, 'value', self.expr(comps[0]))
                if op is not None:
                    return A.CaseItem(line, 'compare', self.expr(comps[0]), op=op)
        self.error('αυτή η συνθήκη του case δεν έχει αντίστοιχο στο ΕΠΙΛΕΞΕ', part)

    # ---- expressions ----

    def name(self, pyname_):
        u = self.cur
        if u.kind == 'function' and u.result is not None and pyname_ == u.result:
            return u.name
        if pyname_ in self.renames and unescape(pyname_) not in u.types:
            return self.renames[pyname_]
        return unescape(pyname_)

    def assigned(self, name):
        """Is name given a value anywhere in the program (so it is a variable, not a built-in)?"""
        if not hasattr(self, '_assigned'):
            self._assigned = {t.id for n in py.walk(self.tree) if isinstance(n, (py.Assign, py.For))
                              for t in py.walk(n.targets[0] if isinstance(n, py.Assign) else n.target)
                              if isinstance(t, py.Name)}
            self._assigned |= {a.arg for n in py.walk(self.tree) if isinstance(n, py.FunctionDef)
                               for a in n.args.args}
        return name in self._assigned

    def unshift(self, e):
        """A Python index of a ΓΛΩΣΣΑ array (from 0) → the ΓΛΩΣΣΑ index (from 1)."""
        n = int_literal(e)
        if n is not None:
            return A.Num(e.lineno, n + 1)
        if isinstance(e, py.BinOp) and isinstance(e.op, (py.Add, py.Sub)) and int_literal(e.right) is not None \
                and int_literal(e.right) >= 0:
            c = int_literal(e.right)
            if isinstance(e.op, py.Sub):
                if c == 1:
                    return self.expr(e.left)
                return A.Binary(e.lineno, '-', self.expr(e.left), A.Num(e.lineno, c - 1))
            return A.Binary(e.lineno, '+', self.expr(e.left), A.Num(e.lineno, c + 1))
        return A.Binary(e.lineno, '+', self.expr(e), A.Num(e.lineno, 1))

    def unplus(self, e, k):
        """The ΓΛΩΣΣΑ end value E whose range bound E + k Python wrote as e."""
        n = int_literal(e)
        if n is not None:
            return A.Num(e.lineno, n - k)
        if isinstance(e, py.BinOp) and isinstance(e.op, (py.Add, py.Sub)) and int_literal(e.right) is not None \
                and int_literal(e.right) >= 0:
            t = int_literal(e.right) * (1 if isinstance(e.op, py.Add) else -1)
            m = t - k
            if m == 0:
                return self.expr(e.left)
            return A.Binary(e.lineno, '+' if m > 0 else '-', self.expr(e.left), A.Num(e.lineno, abs(m)))
        return A.Binary(e.lineno, '-' if k > 0 else '+', self.expr(e), A.Num(e.lineno, abs(k)))

    def expr(self, e):
        line = getattr(e, 'lineno', None)
        if isinstance(e, py.Constant):
            v = e.value
            if isinstance(v, bool):
                return A.Bool(line, v)
            if isinstance(v, (int, float)):
                return A.Num(line, v)
            if isinstance(v, str):
                return A.Str(line, v)
            if v is None:
                return A.NoneLit(line)
            self.error(f'η τιμή {v!r} δεν έχει αντίστοιχο στη ΓΛΩΣΣΑ++', e)
        if isinstance(e, py.Name):
            if self.greek and e.id not in self.defs and unescape(e.id) not in self.cur.types \
                    and e.id not in self.renames and builtin_greek(e.id) and not self.assigned(e.id):
                return A.Name(line, builtin_greek(e.id))   # len as a value is ΜΗΚΟΣ
            return A.Name(line, self.name(e.id))
        if isinstance(e, py.UnaryOp):
            if isinstance(e.op, py.Not):
                return A.Unary(line, 'ΟΧΙ', self.expr(e.operand))
            if isinstance(e.op, (py.USub, py.UAdd)):
                return A.Unary(line, '-' if isinstance(e.op, py.USub) else '+', self.expr(e.operand))
            self.unsupported(e)
        if isinstance(e, py.BinOp):
            op = BIN.get(type(e.op))
            if op is None:
                self.error('αυτός ο τελεστής της Python δεν έχει αντίστοιχο στη ΓΛΩΣΣΑ++', e)
            return A.Binary(line, op, self.expr(e.left), self.expr(e.right))
        if isinstance(e, py.BoolOp):
            op = 'ΚΑΙ' if isinstance(e.op, py.And) else 'Η'
            node = self.expr(e.values[0])
            for v in e.values[1:]:
                node = A.Binary(line, op, node, self.expr(v))
            return node
        if isinstance(e, py.Compare):
            if len(e.ops) != 1:
                self.error('η διπλή σύγκριση (a < b < c) γράφεται με ΚΑΙ', e)
            if isinstance(e.ops[0], (py.In, py.NotIn)):
                node = A.Binary(line, 'ΣΤΟ', self.expr(e.left), self.expr(e.comparators[0]))
                return A.Unary(line, 'ΟΧΙ', node) if isinstance(e.ops[0], py.NotIn) else node
            op = CMP.get(type(e.ops[0]))
            if op is None:
                self.error('οι τελεστές is, is not δεν έχουν αντίστοιχο στη ΓΛΩΣΣΑ++', e)
            return A.Binary(line, op, self.expr(e.left), self.expr(e.comparators[0]))
        if isinstance(e, py.Call):
            return self.call(e)
        if isinstance(e, py.Attribute):
            return A.Attr(line, self.expr(e.value), method_greek(e.attr) if self.greek else e.attr)
        if isinstance(e, py.Subscript):
            return self.subscript(e)
        if isinstance(e, py.List):
            return A.ListLit(line, [self.expr(x) for x in e.elts])
        if isinstance(e, py.Dict):
            if any(k is None for k in e.keys):
                self.error('το ** μέσα σε λεξικό δεν έχει αντίστοιχο', e)
            return A.DictLit(line, [(self.expr(k), self.expr(v)) for k, v in zip(e.keys, e.values)])
        self.unsupported(e)

    def call(self, e):
        line = e.lineno
        if any(isinstance(a, py.Starred) for a in e.args) or any(k.arg is None for k in e.keywords):
            self.error('τα *args και **kwargs δεν έχουν αντίστοιχο', e)
        args = [self.expr(a) for a in e.args]
        kwargs = [(k.arg, self.expr(k.value)) for k in e.keywords]
        f = e.func
        if isinstance(f, py.Name):
            fid = f.id
            local = unescape(fid) in self.cur.types
            if fid in ('div', 'mod') and len(args) == 2 and not kwargs and not local and fid not in self.defs:
                return A.Binary(line, fid.upper(), args[0], args[1])
            if fid in self.defs:
                return A.Call(line, unescape(fid), args, kwargs)
            if not local and self.program_mode and fid == 'int' and len(args) == 1:
                return A.Call(line, 'Α_Μ', args)
            if not local and self.program_mode and fid == 'abs' and len(args) == 1:
                return A.Call(line, 'Α_Τ', args)
            if fid in self.renames and not local:
                return A.Call(line, self.renames[fid], args, kwargs)
            if self.greek and not local and builtin_greek(fid):
                return A.Call(line, builtin_greek(fid), args, kwargs)
            return A.Call(line, unescape(fid), args, kwargs)
        if isinstance(f, py.Attribute) and isinstance(f.value, py.Name) and f.value.id == 'math' \
                and self.math_glossa and f.attr in MATH_GREEK:
            if f.attr in ('sin', 'cos', 'tan'):
                return A.Call(line, MATH_GREEK[f.attr], [self.expr(e.args[0].args[0])])
            return A.Call(line, MATH_GREEK[f.attr], args)
        return A.CallExpr(line, self.expr(f), args, kwargs)

    def subscript(self, e):
        line = e.lineno
        chain = []
        node = e
        while isinstance(node, py.Subscript):
            chain.insert(0, node.slice)
            node = node.value
        if isinstance(node, py.Name) and unescape(node.id) in self.cur.arrays \
                and len(chain) == self.cur.arrays[unescape(node.id)]:
            idx = [self.unshift(i) if self.base == 1 else self.expr(i) for i in chain]
            return A.Index(line, self.name(node.id), idx)

        def items(sl):
            if isinstance(sl, py.Slice):
                if sl.step is not None:
                    self.error('το βήμα σε κομμάτι λίστας (a:b:c) δεν έχει ακόμα αντίστοιχο', sl)
                lo = None if sl.lower is None else self.expr(sl.lower)
                hi = None if sl.upper is None else self.unplus(sl.upper, 1)
                return [A.SliceItem(line, lo, hi)]
            if isinstance(sl, py.Tuple):
                return [self.expr(x) for x in sl.elts]
            return [self.expr(sl)]

        if isinstance(e.value, py.Name):
            return A.Index(line, self.name(e.value.id), items(e.slice))
        return A.Subscript(line, self.expr(e.value), items(e.slice))


# Helpers over the ΓΛΩΣΣΑ tree, for fill_array_params.

def all_statements(stmts):
    for s in stmts:
        yield s
        for b in bodies(s):
            yield from all_statements(b)


def bodies(s):
    if isinstance(s, A.If):
        return [b for _, b in s.branches] + ([s.orelse] if s.orelse is not None else [])
    if isinstance(s, A.Select):
        return [b for _, b in s.cases] + ([s.orelse] if s.orelse is not None else [])
    if isinstance(s, (A.While, A.RepeatUntil, A.For, A.ForEach)):
        return [s.body]
    return []


def exprs(s):
    from .to_python import exprs_of
    return exprs_of(s)


def sub_exprs(e):
    from .to_python import sub_exprs as walk
    return walk(e)


def unround_comparisons(tree):
    """round(a, 8) == round(b, 8) is how plain ΓΛΩΣΣΑ compares reals (as Ο Διερμηνευτής
    της ΓΛΩΣΣΑΣ): it comes back as a = b. Only when every side is rounded so."""
    def r8(n):
        return (isinstance(n, py.Call) and isinstance(n.func, py.Name) and n.func.id == 'round'
                and len(n.args) == 2 and not n.keywords and isinstance(n.args[1], py.Constant)
                and n.args[1].value == 8)
    for node in py.walk(tree):
        if isinstance(node, py.Compare) and all(r8(x) for x in [node.left, *node.comparators]):
            node.left = node.left.args[0]
            node.comparators = [c.args[0] for c in node.comparators]


def separate_case_twins(tree):
    """Case and accents do not matter in ΓΛΩΣΣΑ++ names, but they do in Python:
    X and x are two names there. When two Python names differ only so, every
    spelling after the first gets a number (x becomes x_2), so they stay two
    names in ΓΛΩΣΣΑ++. Names after a dot and keyword arguments are not names
    of the program and are left alone."""
    from .lexer import canonical
    spellings = {}
    def note(name):
        if name:
            seen = spellings.setdefault(canonical(name), [])
            if name not in seen:
                seen.append(name)
    for node in py.walk(tree):
        if isinstance(node, py.Name):
            note(node.id)
        elif isinstance(node, py.arg):
            note(node.arg)
        elif isinstance(node, (py.FunctionDef, py.AsyncFunctionDef, py.ClassDef)):
            note(node.name)
        elif isinstance(node, py.alias):
            note(node.asname or node.name.split('.')[0])
    taken = {canonical(n) for names in spellings.values() for n in names}
    new = {}
    for names in spellings.values():
        for name in names[1:]:
            k = 2
            while canonical(f'{name}_{k}') in taken:
                k += 1
            new[name] = f'{name}_{k}'
            taken.add(canonical(new[name]))
    if not new:
        return
    for node in py.walk(tree):
        if isinstance(node, py.Name) and node.id in new:
            node.id = new[node.id]
        elif isinstance(node, py.arg) and node.arg in new:
            node.arg = new[node.arg]
        elif isinstance(node, (py.FunctionDef, py.AsyncFunctionDef, py.ClassDef)) and node.name in new:
            node.name = new[node.name]
        elif isinstance(node, py.alias) and node.asname in new:
            node.asname = new[node.asname]


def greek_variable_names(tree):
    """English variable names from the dictionary become Greek (model → μοντέλο),
    unless the Greek name is used in the program too."""
    from .lexer import canonical
    from .names import variable_greek
    names = {n.id for n in py.walk(tree) if isinstance(n, py.Name)} | \
            {n.arg for n in py.walk(tree) if isinstance(n, py.arg)}
    used = {canonical(n) for n in names}
    defined = {n.name for n in py.walk(tree) if isinstance(n, (py.FunctionDef, py.AsyncFunctionDef, py.ClassDef))}
    new = {}
    for n in names - defined:
        g = variable_greek(n)
        if g and canonical(g) not in used:
            new[n] = g
    for node in py.walk(tree):
        if isinstance(node, py.Name) and node.id in new:
            node.id = new[node.id]
        elif isinstance(node, py.arg) and node.arg in new:
            node.arg = new[node.arg]


def from_python(source, greek=True):
    """Python source → ΓΛΩΣΣΑ++ source."""
    return to_glossa(Converter(source, greek).convert())


def python_to_tree(source, greek=True):
    return Converter(source, greek).convert()
