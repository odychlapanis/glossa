"""Errors with plain Greek messages and the line they refer to."""


class GlossaError(Exception):
    """Base class. `line` is the 1-based line of the ΓΛΩΣΣΑ program, or None."""

    kind = 'Λάθος'

    def __init__(self, message, line=None):
        super().__init__(message)
        self.message = message
        self.line = line

    def __str__(self):
        if self.line is None:
            return self.message
        return f'Γραμμή {self.line}: {self.message}'


class SyntaxGlossaError(GlossaError):
    """The program cannot be read: a word is missing, misspelled or out of place."""

    kind = 'Συντακτικό λάθος'


class SemanticGlossaError(GlossaError):
    """The program reads correctly but breaks a rule: undeclared name, wrong type."""

    kind = 'Λάθος'


class RuntimeGlossaError(GlossaError):
    """The program stopped while running: division by zero, index out of range."""

    kind = 'Λάθος εκτέλεσης'
