"""glossapp run | to-py

    glossapp run πρόγραμμα.glo        run a ΓΛΩΣΣΑ program
    glossapp to-py πρόγραμμα.glo      print the Python translation
    glossapp from-py πρόγραμμα.py     print the ΓΛΩΣΣΑ++ translation of Python

A file ending in .gpp, or the option --plus, is read as ΓΛΩΣΣΑ++.
"""

import argparse
import sys

from .errors import GlossaError
from .run import run
from .files import read_program, write_program
from .to_python import to_python


def main(argv=None):
    parser = argparse.ArgumentParser(prog='glossapp', description='ΓΛΩΣΣΑ και ΓΛΩΣΣΑ++')
    sub = parser.add_subparsers(dest='command', required=True)
    ex = sub.add_parser('export', help='αρχεία ΓΛΩΣΣΑΣ για τους διερμηνείς των Windows (UTF-16, CRLF)')
    ex.add_argument('files', nargs='+', help='αρχεία .glo ή .gpp')
    ex.add_argument('--out', required=True, help='φάκελος όπου γράφονται')
    for name, help_text in (('run', 'εκτέλεση προγράμματος'), ('to-py', 'μετάφραση σε Python'),
                            ('from-py', 'μετάφραση από Python σε ΓΛΩΣΣΑ++')):
        p = sub.add_parser(name, help=help_text)
        p.add_argument('file', help='αρχείο ΓΛΩΣΣΑΣ, ή - για την είσοδο')
        if name == 'from-py':
            p.add_argument('--out', help='γράψε το αποτέλεσμα σε αρχείο, στη μορφή των διερμηνέων των Windows')
            p.add_argument('--utf8', action='store_true', help='με --out: απλό UTF-8 αντί για UTF-16')
        p.add_argument('--plus', action='store_true', help='ΓΛΩΣΣΑ++ (αυτόματα για αρχεία .gpp)')
        if name == 'from-py':
            p.add_argument('--english', action='store_true', help='ονόματα βιβλιοθηκών στα αγγλικά')
        if name == 'to-py':
            p.add_argument('--standalone', action='store_true', help='Python που τρέχει χωρίς το glossapp')
    args = parser.parse_args(argv)
    if args.command == 'export':
        import os
        os.makedirs(args.out, exist_ok=True)
        for path in args.files:
            target = os.path.join(args.out, os.path.basename(path))
            write_program(target, read_program(path), windows=True)
            print(target)
        return 0
    if args.file == '-':
        source = sys.stdin.read()
    else:
        source = read_program(args.file)
    plus = getattr(args, 'plus', False) or args.file.endswith('.gpp')
    try:
        if args.command == 'run':
            run(source, plus)
        elif args.command == 'from-py':
            from .from_python import from_python
            result = from_python(source, greek=not args.english)
            if args.out:
                write_program(args.out, result, windows=not args.utf8)
            else:
                sys.stdout.write(result)
        else:
            sys.stdout.write(to_python(source, plus, standalone=args.standalone))
    except GlossaError as e:
        print(f'{e.kind}: {e}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
