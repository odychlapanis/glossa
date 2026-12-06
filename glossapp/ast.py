"""Syntax tree for ΓΛΩΣΣΑ. Every node keeps the line it starts on, for messages."""

from dataclasses import dataclass, field
from typing import Optional

# Types: 'ΑΚΕΡΑΙΑ', 'ΠΡΑΓΜΑΤΙΚΗ', 'ΧΑΡΑΚΤΗΡΑΣ', 'ΛΟΓΙΚΗ'
TYPE_OF_SECTION = {
    'ΑΚΕΡΑΙΕΣ': 'ΑΚΕΡΑΙΑ', 'ΠΡΑΓΜΑΤΙΚΕΣ': 'ΠΡΑΓΜΑΤΙΚΗ',
    'ΧΑΡΑΚΤΗΡΕΣ': 'ΧΑΡΑΚΤΗΡΑΣ', 'ΛΟΓΙΚΕΣ': 'ΛΟΓΙΚΗ',
}


@dataclass
class Node:
    line: int


# ---- expressions ----

@dataclass
class Num(Node):
    value: object  # int or float


@dataclass
class Str(Node):
    value: str


@dataclass
class Bool(Node):
    value: bool


@dataclass
class Name(Node):
    id: str


@dataclass
class Index(Node):
    name: str
    indices: list


@dataclass
class Call(Node):
    func: str
    args: list
    kwargs: list = field(default_factory=list)  # [(name, expr)], ΓΛΩΣΣΑ++


# ---- ΓΛΩΣΣΑ++ expressions ----

@dataclass
class Attr(Node):
    value: Node
    attr: str


@dataclass
class CallExpr(Node):
    """A call of anything but a plain name: x.μέθοδος(...), f(1)(2)."""
    func: Node
    args: list
    kwargs: list = field(default_factory=list)


@dataclass
class Subscript(Node):
    """Indexing of anything but a declared ΓΛΩΣΣΑ array: lists, dictionaries, library objects."""
    value: Node
    indices: list


@dataclass
class SliceItem(Node):
    """λ[α..β] inside an index: both ends included, either may be left out."""
    lo: Optional[Node]
    hi: Optional[Node]


@dataclass
class NoneLit(Node):
    """ΤΙΠΟΤΑ, Python's None."""


@dataclass
class ListLit(Node):
    items: list


@dataclass
class DictLit(Node):
    items: list  # [(key, value)]


@dataclass
class Unary(Node):
    op: str  # '-', '+', 'ΟΧΙ'
    operand: Node


@dataclass
class Binary(Node):
    op: str  # + - * / ^ DIV MOD = <> < > <= >= ΚΑΙ Η
    left: Node
    right: Node


# ---- statements ----

@dataclass
class Assign(Node):
    target: Node  # Name or Index
    value: Node


@dataclass
class Write(Node):
    items: list


@dataclass
class Read(Node):
    targets: list


@dataclass
class If(Node):
    branches: list            # [(condition, body)], the first is ΑΝ, the rest ΑΛΛΙΩΣ_ΑΝ
    orelse: Optional[list]    # ΑΛΛΙΩΣ body or None


@dataclass
class CaseItem(Node):
    kind: str                 # 'value', 'range', 'compare'
    a: Node
    b: Optional[Node] = None  # end of range
    op: Optional[str] = None  # comparison operator for 'compare'


@dataclass
class Select(Node):
    subject: Node
    cases: list               # [(list of CaseItem, body)]
    orelse: Optional[list]


@dataclass
class While(Node):
    cond: Node
    body: list


@dataclass
class RepeatUntil(Node):
    body: list
    cond: Node
    until_line: int = 0


@dataclass
class For(Node):
    var: str
    start: Node
    end: Node
    step: Optional[Node]
    body: list


@dataclass
class CallProc(Node):
    name: str
    args: list


# ---- ΓΛΩΣΣΑ++ statements ----

@dataclass
class ForEach(Node):
    var: str
    iterable: Node
    body: list
    more: list = field(default_factory=list)   # ΓΙΑ_ΚΑΘΕ α, β ΣΤΟ ...: the names after the first

    @property
    def names(self):
        return [self.var] + self.more


@dataclass
class Break(Node):
    pass


@dataclass
class Continue(Node):
    pass


@dataclass
class Return(Node):
    value: Optional[Node]


@dataclass
class ExprStmt(Node):
    """A library call used as a statement: μοντέλο.εκπαίδευσε(Χ, Υ)."""
    value: Node


@dataclass
class Import(Node):
    module: str               # dotted name
    names: list               # [(name, alias or None)] for ΑΠΟ ... ΧΡΗΣΗ; empty for ΧΡΗΣΗ
    alias: Optional[str] = None


# ---- declarations and units ----

@dataclass
class VarDecl(Node):
    name: str
    type: str                 # ΑΚΕΡΑΙΑ, ΠΡΑΓΜΑΤΙΚΗ, ΧΑΡΑΚΤΗΡΑΣ, ΛΟΓΙΚΗ
    dims: list = field(default_factory=list)  # expressions; empty for a scalar
    written: str = ''         # the spelling at the declaration, for messages (name is the unified one)


@dataclass
class ConstDecl(Node):
    name: str
    value: Node


@dataclass
class Unit(Node):
    kind: str                 # 'program', 'function', 'procedure'
    name: str
    params: list              # parameter names
    return_type: Optional[str]
    consts: list
    vars: list
    body: list
    end_line: int = 0
    comments: list = field(default_factory=list)


@dataclass
class Program(Node):
    main: Unit
    subprograms: list
    imports: list = field(default_factory=list)
    base: int = 1             # ΔΕΙΚΤΕΣ_ΑΠΟ
    plus: bool = False        # ΓΛΩΣΣΑ++
