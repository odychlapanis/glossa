"""glossapp: ΓΛΩΣΣΑ, and later ΓΛΩΣΣΑ++, translated to Python and run."""

from .errors import GlossaError, RuntimeGlossaError, SemanticGlossaError, SyntaxGlossaError
from .parser import parse
from .run import run, run_with_input
from .from_python import from_python
from .to_python import to_python, translate

__all__ = ['GlossaError', 'SyntaxGlossaError', 'SemanticGlossaError', 'RuntimeGlossaError',
           'parse', 'run', 'run_with_input', 'to_python', 'translate', 'from_python']


def load_ipython_extension(shell):
    """%load_ext glossapp"""
    from .notebook import load
    load(shell)


from .notebook import load_in_notebook as _load_in_notebook  # noqa: E402

_load_in_notebook()
