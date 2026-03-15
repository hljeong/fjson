import argparse
from contextlib import ExitStack
import sys

from fjson import FJson


def main():
    parser = argparse.ArgumentParser(prog="fjson", description="parse json files")
    parser.add_argument("file", help="json file to parse, or - for stdin")
    args = parser.parse_args()

    with ExitStack() as stack:
        if args.file == "-":
            f = sys.stdin
        else:
            try:
                f = stack.enter_context(open(args.file))
            except FileNotFoundError:
                print(f"fjson: {args.file}: no such file", file=sys.stderr)
                sys.exit(1)

            except IsADirectoryError:
                print(f"fjson: {args.file}: is a directory", file=sys.stderr)
                sys.exit(1)
        try:
            FJson.as_py(FJson(f).open())

        except ValueError as e:
            print(f"fjson: {e}", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
