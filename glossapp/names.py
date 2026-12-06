"""The ΓΛΩΣΣΑ++ dictionary (names.yaml): Greek names → Python names."""

from functools import lru_cache
from pathlib import Path

import yaml

from .lexer import canonical


@lru_cache(maxsize=1)
def _tables():
    data = yaml.safe_load((Path(__file__).parent / 'names.yaml').read_text(encoding='utf-8'))
    builtins = {canonical(k): v for k, v in (data.get('builtins') or {}).items()}
    methods = {canonical(k): v for k, v in (data.get('methods') or {}).items()}
    modules = {canonical(k): v for k, v in (data.get('modules') or {}).items()}
    return builtins, methods, modules


@lru_cache(maxsize=1)
def _variables():
    """(canonical Greek → English, English → Greek as the dictionary writes it)."""
    data = yaml.safe_load((Path(__file__).parent / 'names.yaml').read_text(encoding='utf-8'))
    table = data.get('variables') or {}
    return {canonical(k): v for k, v in table.items()}, {v: k for k, v in table.items()}


def variable_english(name):
    """The English name Python programmers use for a ΓΛΩΣΣΑ++ variable name, or None."""
    return _variables()[0].get(canonical(name))


def variable_greek(name):
    """The ΓΛΩΣΣΑ++ name for an English Python variable name, or None."""
    return _variables()[1].get(name)


def builtin_python(name):
    """The Python built-in a Greek function name stands for, or None."""
    return _tables()[0].get(canonical(name))


def method_python(name):
    """The Python name for a name written after a dot; unchanged if not in the dictionary."""
    return _tables()[1].get(canonical(name), name)


def module_python(name):
    """The Python library a Greek library name stands for; unchanged if not in the dictionary."""
    return _tables()[2].get(canonical(name), name)


@lru_cache(maxsize=1)
def _reverse():
    """Python name → Greek name, in the dictionary's own spelling (first entry wins)."""
    data = yaml.safe_load((Path(__file__).parent / 'names.yaml').read_text(encoding='utf-8'))
    out = []
    for section in ('builtins', 'methods', 'modules'):
        table = {}
        for greek, python in (data.get(section) or {}).items():
            table.setdefault(python, greek)
        out.append(table)
    return out


def builtin_greek(name):
    return _reverse()[0].get(name)


def method_greek(name):
    return _reverse()[1].get(name, name)


def module_greek(name):
    return _reverse()[2].get(name, name)
