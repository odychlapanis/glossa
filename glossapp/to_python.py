"""ΓΛΩΣΣΑ → Python.

The Python is meant to be read by students: plain `for ... in range`, `print`,
`int(input())`, lists, and functions that return what a ΔΙΑΔΙΚΑΣΙΑ gives back.
Names and comments stay as written. `linemap` maps each Python line to the
ΓΛΩΣΣΑ line it came from, for error messages.
"""

import keyword

from . import ast as A
from .checker import ANY, BOOL, INT, REAL, STR, Checker, builtin_key
from .names import builtin_python, method_python, module_python
from .parser import parse

PY_TYPE = {INT: 'int', REAL: 'float', STR: 'str', BOOL: 'bool'}
READ_FUNC = {INT: 'int(input())', REAL: 'float(input())', STR: 'input()', BOOL: 'λογική(input())',
             ANY: 'διάβασε()'}
BUILTIN_PY = {'ΗΜ': 'math.sin', 'ΣΥΝ': 'math.cos', 'ΕΦ': 'math.tan', 'Τ_Ρ': 'math.sqrt',
              'ΛΟΓ': 'math.log', 'Ε': 'math.exp', 'Α_Μ': 'int', 'Α_Τ': 'abs'}
COMPARE_PY = {'=': '==', '<>': '!=', '<': '<', '>': '>', '<=': '<=', '>=': '>=', 'ΣΤΟ': 'in'}
RESERVED = set(keyword.kwlist) | set(keyword.softkwlist) | {
    'print', 'input', 'int', 'float', 'str', 'bool', 'range', 'abs', 'math', 'Final',
    'div', 'mod', 'πίνακας', 'λογική', 'διάβασε', 'μορφή', 'βήμα_ΓΙΑ', 'list', 'len', 'main'}

# Python precedence levels used to decide parentheses.
P_OR, P_AND, P_NOT, P_CMP, P_ADD, P_MUL, P_UNARY, P_POW, P_ATOM = 1, 2, 3, 4, 6, 7, 8, 9, 10


ENGLISH = {}     # ΓΛΩΣΣΑ++ name → English Python name, for the translation in progress


def pyname(name):
    name = ENGLISH.get(name, name)
    return name + '_' if name in RESERVED else name


def english_names(source, plus):
    """ΓΛΩΣΣΑ++ variable names that Python gets in English (μοντέλο → model),
    from the dictionary, unless the English name is used in the program too."""
    if not plus:
        return {}
    from .lexer import canonical, tokenize
    from .names import variable_english
    tokens = tokenize(source, plus=True)
    names = {t.value for k, t in enumerate(tokens) if t.kind == 'NAME'
             and not (k > 0 and tokens[k - 1].kind == 'OP' and tokens[k - 1].value == '.')}
    used = {canonical(n) for n in names}
    units = {canonical(tokens[k + 1].value) for k, t in enumerate(tokens[:-1])
             if t.kind == 'KEYWORD' and t.value in ('ΠΡΟΓΡΑΜΜΑ', 'ΣΥΝΑΡΤΗΣΗ', 'ΔΙΑΔΙΚΑΣΙΑ', 'ΚΛΑΣΗ')
             and tokens[k + 1].kind == 'NAME'}
    out = {}
    for n in names:
        if canonical(n) in units:      # only variables: a function keeps the name it is called by
            continue
        english = variable_english(n)
        if english and canonical(english) not in used:
            out[n] = english
    return out


# ---- walking the tree ----

def exprs_of(stmt):
    """Expressions evaluated directly by a statement (not by nested statements)."""
    if isinstance(stmt, A.Assign):
        return [stmt.value] + (stmt.target.indices if isinstance(stmt.target, A.Index) else [])
    if isinstance(stmt, A.Write):
        return list(stmt.items)
    if isinstance(stmt, A.Read):
        return [ix for t in stmt.targets if isinstance(t, A.Index) for ix in t.indices]
    if isinstance(stmt, A.If):
        return [c for c, _ in stmt.branches]
    if isinstance(stmt, A.Select):
        out = [stmt.subject]
        for items, _ in stmt.cases:
            out += [e for it in items for e in (it.a, it.b) if e is not None]
        return out
    if isinstance(stmt, (A.While, A.RepeatUntil)):
        return [stmt.cond]
    if isinstance(stmt, A.For):
        return [e for e in (stmt.start, stmt.end, stmt.step) if e is not None]
    if isinstance(stmt, A.CallProc):
        return list(stmt.args)
    if isinstance(stmt, A.ForEach):
        return [stmt.iterable]
    if isinstance(stmt, A.Return):
        return [stmt.value] if stmt.value is not None else []
    if isinstance(stmt, A.ExprStmt):
        return [stmt.value]
    return []


def bodies_of(stmt):
    if isinstance(stmt, A.If):
        return [b for _, b in stmt.branches] + ([stmt.orelse] if stmt.orelse is not None else [])
    if isinstance(stmt, A.Select):
        return [b for _, b in stmt.cases] + ([stmt.orelse] if stmt.orelse is not None else [])
    if isinstance(stmt, (A.While, A.RepeatUntil, A.For, A.ForEach)):
        return [stmt.body]
    return []


def all_statements(stmts):
    for s in stmts:
        yield s
        for b in bodies_of(s):
            yield from all_statements(b)


def sub_exprs(e):
    yield e
    if isinstance(e, A.Index):
        for ix in e.indices:
            yield from sub_exprs(ix)
    elif isinstance(e, A.Call):
        for a in e.args:
            yield from sub_exprs(a)
    elif isinstance(e, A.Unary):
        yield from sub_exprs(e.operand)
    elif isinstance(e, A.Binary):
        yield from sub_exprs(e.left)
        yield from sub_exprs(e.right)
    elif isinstance(e, (A.Attr, A.Subscript, A.CallExpr, A.ListLit, A.DictLit, A.SliceItem)):
        for x in Checker.children(e):
            yield from sub_exprs(x)
    if isinstance(e, A.Call):
        for _, v in e.kwargs:
            yield from sub_exprs(v)


def names_in(e):
    out = set()
    for x in sub_exprs(e):
        if isinstance(x, A.Name):
            out.add(x.id)
        elif isinstance(x, A.Index):
            out.add(x.name)
    return out


def has_call(e):
    return any(isinstance(x, A.Call) for x in sub_exprs(e))


def scalar_writes(stmts, proc_info):
    """Names a statement list may change: <-, ΔΙΑΒΑΣΕ, ΓΙΑ, out arguments of ΚΑΛΕΣΕ."""
    out = set()
    for s in all_statements(stmts):
        if isinstance(s, A.Assign) and isinstance(s.target, A.Name):
            out.add(s.target.id)
        elif isinstance(s, A.Read):
            out |= {t.id for t in s.targets if isinstance(t, A.Name)}
        elif isinstance(s, A.For):
            out.add(s.var)
        elif isinstance(s, A.ForEach):
            out |= set(s.names)
        elif isinstance(s, A.CallProc):
            info = proc_info.get(s.name)
            for i, arg in enumerate(s.args):
                if isinstance(arg, A.Name) and (info is None or i in info['outs']):
                    out.add(arg.id)
    return out


def literal_int(e):
    if isinstance(e, A.Num) and isinstance(e.value, int):
        return e.value
    if isinstance(e, A.Unary) and e.op in '-+':
        v = literal_int(e.operand)
        return None if v is None else (-v if e.op == '-' else v)
    return None


class ProcAnalysis:
    """Which parameters of a ΔΙΑΔΙΚΑΣΙΑ bring a value in, and which give one back.

    ΓΛΩΣΣΑ copies every argument in and every parameter back out. In Python a
    parameter is an argument when the procedure may read it before giving it a
    value, and is returned when the procedure may change it. Arrays are passed
    as lists and changed in place, so they are never returned."""

    def __init__(self, program, scopes):
        self.program = program
        self.scopes = scopes
        self.info = {}
        procs = [u for u in program.subprograms if u.kind == 'procedure']
        for _ in range(3):  # calls between procedures settle in a few rounds
            for u in procs:
                self.info[u.name] = self.analyse(u)

    def analyse(self, unit):
        scope = self.scopes[unit.name]
        scalars = [p for p in unit.params if not scope[p].dims]
        self.read_first = set()
        self.walk(unit.body, set())
        writes = scalar_writes(unit.body, self.info)
        ins, outs = set(), set()
        for i, p in enumerate(unit.params):
            # A parameter comes in when it may be read before it gets a value, and
            # also when the procedure never changes it (even if unused), so that it
            # stays a parameter of the Python function.
            if scope[p].dims or p in self.read_first or p not in writes:
                ins.add(i)
            if p in scalars and p in writes:
                outs.add(i)
        return {'ins': ins, 'outs': outs}

    def read(self, e, assigned):
        self.read_first |= (names_in(e) - assigned)

    def walk(self, stmts, assigned):
        assigned = set(assigned)
        for s in stmts:
            if isinstance(s, A.Assign):
                for e in exprs_of(s):
                    self.read(e, assigned)
                if isinstance(s.target, (A.Attr, A.Subscript)):
                    self.read(s.target, assigned)
                if isinstance(s.target, A.Name):
                    assigned.add(s.target.id)
            elif isinstance(s, A.Read):
                for e in exprs_of(s):
                    self.read(e, assigned)
                assigned |= {t.id for t in s.targets if isinstance(t, A.Name)}
            elif isinstance(s, A.Write):
                for e in s.items:
                    self.read(e, assigned)
            elif isinstance(s, (A.If, A.Select)):
                for e in exprs_of(s):
                    self.read(e, assigned)
                results = [self.walk(b, assigned) for b in bodies_of(s)]
                if s.orelse is not None and results:
                    assigned = set.intersection(*results)
            elif isinstance(s, A.While):
                self.read(s.cond, assigned)
                self.walk(s.body, assigned)
            elif isinstance(s, A.RepeatUntil):
                assigned = self.walk(s.body, assigned)
                self.read(s.cond, assigned)
            elif isinstance(s, A.For):
                for e in exprs_of(s):
                    self.read(e, assigned)
                self.walk(s.body, assigned | {s.var})
                assigned.add(s.var)
            elif isinstance(s, A.ForEach):
                self.read(s.iterable, assigned)
                self.walk(s.body, assigned | set(s.names))
            elif isinstance(s, (A.Return, A.ExprStmt)):
                for e in exprs_of(s):
                    self.read(e, assigned)
            elif isinstance(s, A.Assign):
                pass
            elif isinstance(s, A.CallProc):
                info = self.info.get(s.name)
                for i, arg in enumerate(s.args):
                    if info is None or i in info['ins'] or not isinstance(arg, A.Name):
                        self.read(arg, assigned)
                for i, arg in enumerate(s.args):
                    if isinstance(arg, A.Name) and (info is None or i in info['outs']):
                        assigned.add(arg.id)
        return assigned


class Generator:
    def __init__(self, program, scopes):
        self.program = program
        self.scopes = scopes
        self.units = {u.name: u for u in [program.main] + program.subprograms}
        self.procs = ProcAnalysis(program, scopes).info
        self.lines = []          # (text, ΓΛΩΣΣΑ line or None)
        self.indent = 0
        self.comments = sorted(getattr(program, 'comments', []))
        self.uses = set()        # runtime names, 'math', 'Final'
        self.temp_count = 0
        self.base = getattr(program, 'base', 1)
        self.standalone = False
        # Names bound by imports that the Python writes in English.
        self.renames = {}
        for imp in getattr(program, 'imports', []):
            if imp.names:
                for n, a in imp.names:
                    if a is None and method_python(n) != n:
                        self.renames[n] = method_python(n)
            elif imp.alias is None and module_python(imp.module) != imp.module:
                self.renames[imp.module] = module_python(imp.module)
        self.loops = []          # how ΣΥΝΕΧΙΣΕ must be written in each enclosing loop

    # ---- output ----

    def emit(self, code, src=None):
        if src is not None:
            self.flush_comments(src)
            for k, (line, text, whole) in enumerate(self.comments):
                if line == src and not whole:
                    code += f'  #{text}'
                    del self.comments[k]
                    break
        self.lines.append(('    ' * self.indent + code, src))

    def flush_comments(self, before):
        while self.comments and self.comments[0][0] < before:
            _, text, _ = self.comments.pop(0)
            self.lines.append(('    ' * self.indent + f'#{text}', None))

    def blank(self):
        self.lines.append(('', None))

    # ---- module ----

    def generate(self):
        main = self.program.main
        units = [main] + self.program.subprograms
        body_lines = []
        script = getattr(self.program, 'script', False)
        if script:
            # A script: statements at the top level, functions where they were written.
            self.lines = []
            self.flush_comments(main.line)
            previous = None
            for kind, item in self.program.items:
                if kind == 'unit':
                    if self.lines:
                        self.blank()
                        self.blank()
                    self.unit(item)
                else:
                    if previous == 'unit':
                        self.blank()
                        self.blank()
                    self.top_level()
                    self.statement(item)
                previous = kind
            body_lines = self.lines
        for k, unit in enumerate([] if script else units):
            self.lines = []
            if k == 0:
                self.flush_comments(unit.line)
            else:
                self.blank()
                self.blank()
            self.unit(unit)
            body_lines += self.lines
        self.lines = []
        self.flush_comments(10 ** 9)
        tail = self.lines

        header = []
        if 'math' in self.uses:
            header.append('import math')
        for imp in getattr(self.program, 'imports', []):
            # Greek library and function names become the real Python ones
            # (ΧΡΗΣΗ ΤΥΧΑΙΟ → import random); an alias the student chose stays.
            module = module_python(imp.module)
            if imp.names:
                parts = [method_python(n) + (f' as {a}' if a else '') for n, a in imp.names]
                header.append(f'from {module} import {", ".join(parts)}')
            else:
                header.append(f'import {module}' + (f' as {imp.alias}' if imp.alias else ''))
        if 'Final' in self.uses:
            header.append('from typing import Final')
        runtime = [n for n in ('div', 'mod', 'πίνακας', 'λογική', 'διάβασε', 'μορφή', 'βήμα_ΓΙΑ')
                   if n in self.uses]
        helpers = []
        if runtime and self.standalone:
            # Plain Python with no glossapp: the few helpers are written into the file.
            import inspect
            from . import runtime as rt
            for n in runtime:
                if n != 'πίνακας':
                    helpers += inspect.getsource(getattr(rt, n)).rstrip('\n').split('\n') + ['', '']
        elif runtime:
            header.append(f'from glossapp.runtime import {", ".join(runtime)}')
        lines = [(h, None) for h in header]
        if helpers:
            lines += ([('', None), ('', None)] if lines else []) + [(h, None) for h in helpers[:-2]]
        if lines:
            lines += [('', None), ('', None)]
        lines += body_lines + tail
        if not script:
            lines += [('', None), ('', None), ("if __name__ == '__main__':", None),
                      (f'    {pyname(main.name)}()', None)]
        text = '\n'.join(t for t, _ in lines) + '\n'
        linemap = {i: src for i, (_, src) in enumerate(lines, start=1) if src is not None}
        return text, linemap

    def top_level(self):
        main = self.program.main
        self.cur = main
        self.scope = self.scopes[main.name]
        self.result_name = None
        self.tail_return = False
        self.returns = []
        self.indent = 0

    # ---- units ----

    def unit(self, unit):
        self.cur = unit
        self.scope = self.scopes[unit.name]
        self.result_name = None
        self.tail_return = False
        params = unit.params
        ret_ann = ''
        returns = []
        if unit.kind == 'program':
            sig_params = []
        elif unit.kind == 'function':
            sig_params = params
            ret_ann = f' -> {PY_TYPE[unit.return_type]}' if unit.return_type in PY_TYPE else ''
            self.setup_function(unit)
        else:
            info = self.procs[unit.name]
            sig_params = [p for i, p in enumerate(params) if i in info['ins']]
            returns = [params[i] for i in sorted(info['outs'])]
        self.returns = returns
        sig = ', '.join(pyname(p) + (f': {self.annotation(self.scope[p])}' if self.scope[p].type in PY_TYPE else '')
                        for p in sig_params)
        self.emit(f'def {pyname(unit.name)}({sig}){ret_ann}:', unit.line)
        self.indent += 1
        for c in unit.consts:
            self.uses.add('Final')
            self.emit(f'{pyname(c.name)}: Final = {self.expr(c.value)[0]}', c.line)
        # Parameters first, in their order, as the ΓΛΩΣΣΑ++ printer writes them.
        by_name = {v.name: v for v in unit.vars}
        ordered = [by_name[p] for p in unit.params if p in by_name] + [v for v in unit.vars if v.name not in unit.params]
        for v in ordered:
            if v.name in sig_params:
                continue
            sym = self.scope[v.name]
            if sym.dims:
                self.uses.add('πίνακας')
                sizes = ', '.join(self.expr(d)[0] for d in v.dims) + (', βάση=0' if self.base == 0 else '')
                if self.standalone:
                    # A plain list of the right size, every element without a value.
                    dims = [self.expr(d)[0] for d in v.dims]
                    value = f'[None] * {dims[-1]}'
                    for d in reversed(dims[:-1]):
                        value = f'[{value} for _ in range({d})]'
                    self.emit(f'{pyname(v.name)}: {self.annotation(sym)} = {value}', v.line)
                else:
                    self.emit(f'{pyname(v.name)}: {self.annotation(sym)} = πίνακας({sizes})', v.line)
            else:
                self.emit(f'{pyname(v.name)}: {self.annotation(sym)}', v.line)
        if unit.kind == 'function' and not self.tail_return and unit.return_type in PY_TYPE:
            self.emit(f'{self.result_name}: {PY_TYPE[unit.return_type]}')
        self.block(unit.body, allow_empty=bool(unit.consts or unit.vars))
        if unit.kind == 'function' and not self.tail_return:
            self.emit(f'return {self.result_name}', unit.end_line)
        elif unit.kind == 'function':
            self.flush_comments(unit.end_line + 1)
        elif returns:
            self.emit(f'return {", ".join(pyname(r) for r in returns)}', unit.end_line)
        else:
            self.flush_comments(unit.end_line + 1)
        self.indent -= 1

    def annotation(self, sym):
        t = PY_TYPE[sym.type]
        for _ in sym.dims:
            t = f'list[{t}]'
        return t

    def setup_function(self, unit):
        fname = unit.name
        assigns = [s for s in all_statements(unit.body)
                   if isinstance(s, A.Assign) and isinstance(s.target, A.Name) and s.target.id == fname]
        reads_result = any(isinstance(x, A.Name) and x.id == fname
                           for s in all_statements(unit.body) for e in exprs_of(s) for x in sub_exprs(e))
        tails = []
        has_return = any(isinstance(s, A.Return) for s in all_statements(unit.body))
        if has_return and not assigns and not reads_result:
            self.tail_return = True   # only ΕΠΙΣΤΡΕΨΕ: nothing to add at the end
            self.tails = set()
            return
        if not reads_result and self.tail_assigns(unit.body, fname, tails) and len(tails) == len(assigns):
            self.tail_return = True
            self.tails = {id(s) for s in tails}
            return
        recursive = any(isinstance(x, A.Call) and x.func == fname
                        for s in all_statements(unit.body) for e in exprs_of(s) for x in sub_exprs(e))
        self.result_name = pyname(fname) + ('_' if recursive or fname in RESERVED else '')

    def tail_assigns(self, body, fname, out):
        """True if every path through `body` ends with `fname <- ...`; collects those."""
        if not body:
            return False
        last = body[-1]
        if isinstance(last, A.Assign) and isinstance(last.target, A.Name) and last.target.id == fname:
            out.append(last)
            return True
        if isinstance(last, (A.If, A.Select)) and last.orelse is not None:
            return all(self.tail_assigns(b, fname, out) for b in bodies_of(last))
        return False

    # ---- statements ----

    def block(self, stmts, allow_empty=False):
        if not stmts and not allow_empty:
            self.emit('pass')
        for s in stmts:
            self.statement(s)

    def target(self, t):
        if isinstance(t, A.Name):
            if self.cur.kind == 'function' and t.id == self.cur.name:
                return self.result_name
            return pyname(t.id)
        if isinstance(t, (A.Attr, A.Subscript)):
            return self.expr(t)[0]
        if getattr(t, 'passthrough', False):
            return f'{pyname(t.name)}[{", ".join(self.plain_index(ix) for ix in t.indices)}]'
        return pyname(t.name) + ''.join(f'[{self.index(ix)}]' for ix in t.indices)

    def index(self, ix):
        """The Python index for a ΓΛΩΣΣΑ index that starts at 1 (or as is, with ΔΕΙΚΤΕΣ_ΑΠΟ 0)."""
        if self.base == 0:
            return self.expr(ix)[0]
        n = literal_int(ix)
        if n is not None:
            return str(n - 1)
        if isinstance(ix, A.Binary) and ix.op in '+-':
            k = literal_int(ix.right)
            if k is not None:
                shift = (k if ix.op == '+' else -k) - 1
                left = self.expr(ix.left, P_ADD)[0]
                if shift == 0:
                    return left
                return f'{left} + {shift}' if shift > 0 else f'{left} - {-shift}'
        return f'{self.expr(ix, P_ADD)[0]} - 1'

    def statement(self, s):
        line = s.line
        if isinstance(s, A.Assign):
            if self.tail_return and id(s) in self.tails:
                self.emit(f'return {self.expr(s.value)[0]}', line)
            else:
                self.emit(f'{self.target(s.target)} = {self.expr(s.value)[0]}', line)
        elif isinstance(s, A.Write):
            self.emit(f'print({self.write_items(s.items)})', line)
        elif isinstance(s, A.Read):
            if any(t.ty == BOOL for t in s.targets):
                self.uses.add('λογική')
            if any(t.ty not in READ_FUNC or t.ty == ANY for t in s.targets):
                self.uses.add('διάβασε')
            targets = ', '.join(self.target(t) for t in s.targets)
            values = ', '.join(READ_FUNC.get(t.ty, 'διάβασε()') for t in s.targets)
            self.emit(f'{targets} = {values}', line)
        elif isinstance(s, A.If):
            for k, (cond, body) in enumerate(s.branches):
                word = 'if' if k == 0 else 'elif'
                self.emit(f'{word} {self.expr(cond)[0]}:', cond.line if k else line)
                self.indent += 1
                self.block(body)
                self.indent -= 1
            if s.orelse is not None:
                self.emit('else:')
                self.indent += 1
                self.block(s.orelse)
                self.indent -= 1
        elif isinstance(s, A.Select):
            self.select(s)
        elif isinstance(s, A.While):
            self.emit(f'while {self.expr(s.cond)[0]}:', line)
            self.indent += 1
            self.loops.append(None)
            self.block(s.body)
            self.loops.pop()
            self.indent -= 1
        elif isinstance(s, A.ForEach):
            self.emit(f'for {", ".join(pyname(n) for n in s.names)} in {self.expr(s.iterable)[0]}:', line)
            self.indent += 1
            self.loops.append(None)
            self.block(s.body)
            self.loops.pop()
            self.indent -= 1
        elif isinstance(s, A.Break):
            self.emit('break', line)
        elif isinstance(s, A.Continue):
            # In loops written as while, the step or the ΜΕΧΡΙΣ_ΟΤΟΥ test comes first.
            for code in self.loops[-1] or []:
                self.emit(code, line)
            self.emit('continue', line)
        elif isinstance(s, A.Return):
            if self.cur.kind == 'function':
                self.emit(f'return {self.expr(s.value)[0]}', line)
            elif self.returns:
                self.emit(f'return {", ".join(pyname(r) for r in self.returns)}', line)
            else:
                self.emit('return', line)
        elif isinstance(s, A.ExprStmt):
            self.emit(self.expr(s.value)[0], line)
        elif isinstance(s, A.RepeatUntil):
            self.emit('while True:', line)
            self.indent += 1
            cond = self.expr(s.cond)[0]
            self.loops.append([f'if {cond}:', '    break'])
            self.block(s.body, allow_empty=True)
            self.loops.pop()
            self.emit(f'if {self.expr(s.cond)[0]}:', s.until_line)
            self.indent += 1
            self.emit('break', s.until_line)
            self.indent -= 2
        elif isinstance(s, A.For):
            self.for_loop(s)
        elif isinstance(s, A.CallProc):
            self.call_proc(s)
        else:
            raise AssertionError(s)

    def temp(self, base):
        used = set(self.scope) | set(self.units)
        name = base
        while name in used or name in RESERVED:
            self.temp_count += 1
            name = f'{base}{self.temp_count}'
        self.scope_temp = name
        return name

    def select(self, s):
        """ΕΠΙΛΕΞΕ as Python match: plain values as patterns, the rest as guards."""
        if not s.cases:
            self.block(s.orelse or [])
            return
        if isinstance(s.subject, A.Name):
            subj = self.expr(s.subject)[0]
        else:
            subj = self.temp('επιλογή')
            self.emit(f'{subj} = {self.expr(s.subject)[0]}', s.line)
        self.emit(f'match {subj}:', s.line)
        self.indent += 1
        for items, body in s.cases:
            real = self.rounds(s.subject, *[x for it in items for x in (it.a, it.b) if x is not None])
            if not real and all(it.kind == 'value' and self.literal(it.a) for it in items):
                pattern = ' | '.join(self.expr(it.a)[0] for it in items)
            else:
                parts = []
                sj = f'round({subj}, 8)' if real else subj
                for it in items:
                    a = f'round({self.expr(it.a)[0]}, 8)' if real else self.expr(it.a, P_ADD)[0]
                    if it.kind == 'value':
                        parts.append(f'{sj} == {a}')
                    elif it.kind == 'range':
                        b = f'round({self.expr(it.b)[0]}, 8)' if real else self.expr(it.b, P_ADD)[0]
                        parts.append(f'{a} <= {sj} <= {b}')
                    else:
                        parts.append(f'{sj} {COMPARE_PY[it.op]} {a}')
                pattern = '_ if ' + ' or '.join(parts)
            self.emit(f'case {pattern}:', items[0].line)
            self.indent += 1
            self.block(body)
            self.indent -= 1
        if s.orelse is not None:
            self.emit('case _:')
            self.indent += 1
            self.block(s.orelse)
            self.indent -= 1
        self.indent -= 1

    def rounds(self, *exprs):
        """Plain ΓΛΩΣΣΑ compares reals rounded to 8 decimals, as Ο Διερμηνευτής της
        ΓΛΩΣΣΑΣ does (the book: reals have infinitely many digits), so 0.1 + 0.2 = 0.3.
        ΓΛΩΣΣΑ++ compares as Python."""
        return not self.program.plus and any(getattr(x, 'ty', None) == REAL for x in exprs)

    def rounded(self, code, *exprs):
        return f'round({code}, 8)' if self.rounds(*exprs) else code

    @staticmethod
    def literal(e):
        """A value Python accepts as a match pattern: a number, text or ΑΛΗΘΗΣ/ΨΕΥΔΗΣ."""
        if isinstance(e, (A.Num, A.Str, A.Bool)):
            return True
        return isinstance(e, A.Unary) and e.op == '-' and isinstance(e.operand, A.Num)

    def for_loop(self, s):
        var = pyname(s.var)
        step = 1 if s.step is None else literal_int(s.step)
        body_writes = scalar_writes(s.body, self.procs)
        int_loop = all(e.ty == INT for e in (s.start, s.end) + ((s.step,) if s.step else ())) \
            and self.scope[s.var].type == INT
        used_outside = self.read_outside(s)
        start = self.expr(s.start)[0]
        if int_loop and step not in (None, 0) and s.var not in body_writes and not used_outside:
            if step == 1 and s.step is None and literal_int(s.start) == 0:
                self.emit(f'for {var} in range({self.plus(s.end, 1)}):', s.line)
            elif step == 1 and s.step is None:
                end = self.plus(s.end, 1)
                self.emit(f'for {var} in range({start}, {end}):', s.line)
            else:
                end = self.plus(s.end, 1 if step > 0 else -1)
                self.emit(f'for {var} in range({start}, {end}, {step}):', s.line)
            self.indent += 1
            self.loops.append(None)
            self.block(s.body)
            self.loops.pop()
            self.indent -= 1
            return
        # The ΓΛΩΣΣΑ semantics in full: the variable ends one step past the end value.
        end = self.expr(s.end, P_ADD)[0]
        if (names_in(s.end) & body_writes) or has_call(s.end):
            name = self.temp(f'{s.var}_τέλος')
            self.emit(f'{name} = {end}', s.line)
            end = name
        step_code = None if s.step is None else self.expr(s.step, P_ADD)[0]
        if s.step is not None and step is None:
            # A step held in a variable is computed once, and a 0 stops the program.
            self.uses.add('βήμα_ΓΙΑ')
            name = self.temp(f'{s.var}_βήμα')
            self.emit(f'{name} = βήμα_ΓΙΑ({step_code})', s.line)
            step_code = name
        self.emit(f'{var} = {start}', s.line)
        real = self.rounds(s.start, s.end, *((s.step,) if s.step else ())) \
            or (not self.program.plus and self.scope[s.var].type == REAL)
        v, en = (f'round({var}, 8)', f'round({end}, 8)') if real else (var, end)
        if step is None:
            cond = f'{v} <= {en} if {step_code} > 0 else {v} >= {en}'
        else:
            cond = f'{v} {"<=" if step > 0 else ">="} {en}'
        self.emit(f'while {cond}:', s.line)
        self.indent += 1
        incr = f'{var} -= {-step}' if step is not None and step < 0 else f'{var} += {step_code or 1}'
        self.loops.append([incr])
        self.block(s.body, allow_empty=True)
        self.loops.pop()
        self.emit(incr, s.line)
        self.indent -= 1

    def plus(self, e, k):
        """e + k as Python, folding numbers: ν - 1 + 1 is written ν."""
        n = literal_int(e)
        if n is not None:
            return str(n + k)
        if isinstance(e, A.Binary) and e.op in '+-' and literal_int(e.right) is not None:
            total = (literal_int(e.right) if e.op == '+' else -literal_int(e.right)) + k
            left = self.expr(e.left, P_ADD)[0]
            if total == 0:
                return left
            return f'{left} + {total}' if total > 0 else f'{left} - {-total}'
        code = self.expr(e, P_ADD)[0]
        return f'{code} + {k}' if k > 0 else f'{code} - {-k}'

    def read_outside(self, loop):
        """Is the loop variable read anywhere in the unit outside this loop?"""
        inside = {id(x) for x in all_statements([loop])}
        for s in all_statements(self.cur.body):
            if id(s) in inside:
                continue
            for e in exprs_of(s):
                if loop.var in names_in(e):
                    return True
        return False

    def call_proc(self, s):
        info = self.procs[s.name]
        args = ', '.join(self.expr(a)[0] for i, a in enumerate(s.args) if i in info['ins'])
        call = f'{pyname(s.name)}({args})'
        outs = sorted(info['outs'])
        if not outs:
            self.emit(call, s.line)
            return
        targets = []
        for i in outs:
            a = s.args[i]
            targets.append(self.target(a) if isinstance(a, (A.Name, A.Index)) else '_')
        self.emit(f'{", ".join(targets)} = {call}', s.line)

    # ---- expressions ----

    def expr(self, e, need=0):
        code, prec = self._expr(e)
        if prec < need:
            code = f'({code})'
        return code, max(prec, need)

    def _expr(self, e):
        if isinstance(e, A.Num):
            return repr(e.value), P_ATOM
        if isinstance(e, A.Str):
            return repr(e.value), P_ATOM
        if isinstance(e, A.Bool):
            return ('True' if e.value else 'False'), P_ATOM
        if isinstance(e, A.NoneLit):
            return 'None', P_ATOM
        if isinstance(e, A.Name):
            if self.cur.kind == 'function' and e.id == self.cur.name:
                return self.result_name, P_ATOM
            if e.id in self.renames and e.id not in self.scope:
                return self.renames[e.id], P_ATOM
            if (self.program.plus and e.id not in self.scope and e.id not in self.units
                    and e.id not in self.globals_ and builtin_python(e.id)):
                return builtin_python(e.id), P_ATOM     # ΜΗΚΟΣ as a value is len
            return pyname(e.id), P_ATOM
        if isinstance(e, A.Index):
            return self.target(e), P_ATOM
        if isinstance(e, A.Attr):
            return f'{self.expr(e.value, P_ATOM)[0]}.{method_python(e.attr)}', P_ATOM
        if isinstance(e, A.CallExpr):
            return f'{self.expr(e.func, P_ATOM)[0]}({self.call_args(e.args, e.kwargs)})', P_ATOM
        if isinstance(e, A.Subscript):
            return f'{self.expr(e.value, P_ATOM)[0]}[{", ".join(self.plain_index(i) for i in e.indices)}]', P_ATOM
        if isinstance(e, A.ListLit):
            return f'[{", ".join(self.expr(i)[0] for i in e.items)}]', P_ATOM
        if isinstance(e, A.DictLit):
            return '{' + ', '.join(f'{self.expr(k)[0]}: {self.expr(v)[0]}' for k, v in e.items) + '}', P_ATOM
        if isinstance(e, A.Call):
            key = builtin_key(e.func)
            args = self.call_args(e.args, e.kwargs)
            if (self.program.plus and e.func not in self.units and e.func not in self.scope
                    and e.func not in self.globals_ and builtin_python(e.func)):
                return f'{builtin_python(e.func)}({args})', P_ATOM
            if key is not None and e.func not in self.units and e.func not in self.scope:
                f = BUILTIN_PY[key]
                if f.startswith('math.'):
                    self.uses.add('math')
                if key in ('ΗΜ', 'ΣΥΝ', 'ΕΦ'):
                    # ΓΛΩΣΣΑ gives angles in degrees, as school maths does.
                    return f'{f}(math.radians({args}))', P_ATOM
                return f'{f}({args})', P_ATOM
            if e.func in self.renames and e.func not in self.scope:
                return f'{self.renames[e.func]}({args})', P_ATOM
            return f'{pyname(e.func)}({args})', P_ATOM
        if isinstance(e, A.Unary):
            if e.op == 'ΟΧΙ':
                o = e.operand
                if isinstance(o, A.Binary) and o.op == 'ΣΤΟ':
                    return (f'{self.expr(o.left, P_CMP + 1)[0]} not in '
                            f'{self.expr(o.right, P_CMP + 1)[0]}'), P_CMP
                return f'not {self.expr(e.operand, P_NOT)[0]}', P_NOT
            return f'{e.op}{self.expr(e.operand, P_UNARY)[0]}', P_UNARY
        if isinstance(e, A.Binary):
            op = e.op
            if op in ('PDIV', 'PMOD'):
                py = '//' if op == 'PDIV' else '%'
                return f'{self.expr(e.left, P_MUL)[0]} {py} {self.expr(e.right, P_MUL + 1)[0]}', P_MUL
            if op in ('DIV', 'MOD'):
                self.uses.add(op.lower())
                return f'{op.lower()}({self.expr(e.left)[0]}, {self.expr(e.right)[0]})', P_ATOM
            if op == 'Η':
                return f'{self.expr(e.left, P_OR)[0]} or {self.expr(e.right, P_OR + 1)[0]}', P_OR
            if op == 'ΚΑΙ':
                return f'{self.expr(e.left, P_AND)[0]} and {self.expr(e.right, P_AND + 1)[0]}', P_AND
            if op in COMPARE_PY:
                left, right = self.expr(e.left, P_CMP + 1)[0], self.expr(e.right, P_CMP + 1)[0]
                if self.rounds(e.left, e.right):
                    left, right = f'round({self.expr(e.left)[0]}, 8)', f'round({self.expr(e.right)[0]}, 8)'
                return f'{left} {COMPARE_PY[op]} {right}', P_CMP
            if op == '^':
                # ΓΛΩΣΣΑ evaluates 2^3^2 left to right; Python's ** goes right to left.
                return f'{self.expr(e.left, P_POW + 1)[0]} ** {self.expr(e.right, P_UNARY)[0]}', P_POW
            prec = P_ADD if op in '+-' else P_MUL
            return f'{self.expr(e.left, prec)[0]} {op} {self.expr(e.right, prec + 1)[0]}', prec
        raise AssertionError(e)


    def plain_index(self, ix):
        """An index of a list, text or library object: as is; α..β becomes α:β + 1."""
        if isinstance(ix, A.SliceItem):
            lo = '' if ix.lo is None else self.expr(ix.lo, P_ADD)[0]
            hi = '' if ix.hi is None else self.plus(ix.hi, 1)
            return f'{lo}:{hi}'
        return self.expr(ix)[0]

    def write_items(self, items):
        """The arguments of print for a ΓΡΑΨΕ. ΓΛΩΣΣΑ++ prints as Python (a space between
        items). Plain ΓΛΩΣΣΑ follows the book and Ο Διερμηνευτής της ΓΛΩΣΣΑΣ: nothing is
        added between items, except one space between two numbers in a row. That space is
        written " " so that Python → ΓΛΩΣΣΑ can tell it from a ' ' in the program."""
        parts = [self.write_item(e) for e in items]
        if self.program.plus or len(parts) < 2:
            return ', '.join(parts)
        out = []
        for k, (e, code) in enumerate(zip(items, parts)):
            if k and getattr(items[k - 1], 'ty', None) in (INT, REAL) and getattr(e, 'ty', None) in (INT, REAL):
                out.append('" "')  # double quotes: added here, not written in the program
            out.append(code)
        return ', '.join(out) + ", sep=''"

    def write_item(self, e):
        """A ΓΡΑΨΕ item. In plain ΓΛΩΣΣΑ reals and logical values go through μορφή
        (ΑΛΗΘΗΣ, 0.3, 4.0); ΓΛΩΣΣΑ++ prints as Python does (True, 0.30000000000000004,
        None), so that Python → ΓΛΩΣΣΑ++ → Python stays exact."""
        code = self.expr(e)[0]
        if not self.program.plus and getattr(e, 'ty', None) in (REAL, BOOL):
            self.uses.add('μορφή')
            return f'μορφή({code})'
        return code

    def call_args(self, args, kwargs):
        parts = [self.expr(a)[0] for a in args] + [f'{k}={self.expr(v)[0]}' for k, v in kwargs]
        return ', '.join(parts)


def translate(source, plus=False, standalone=False):
    """ΓΛΩΣΣΑ (or ΓΛΩΣΣΑ++) source → (Python source, {python line: ΓΛΩΣΣΑ line})."""
    program = parse(source, plus)
    checker = Checker(program)
    scopes = checker.check()
    gen = Generator(program, scopes)
    gen.standalone = standalone
    gen.globals_ = checker.globals
    ENGLISH.clear()
    ENGLISH.update(english_names(source, plus))
    try:
        return gen.generate()
    finally:
        ENGLISH.clear()


def to_python(source, plus=False, standalone=False):
    """standalone=True writes Python that runs without glossapp: plain lists for
    arrays (no bounds messages in Greek) and the helpers it needs written in."""
    return translate(source, plus, standalone)[0]
