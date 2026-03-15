import argparse
import io
import sys

from fjson import FJson


def main():
    parser = argparse.ArgumentParser(prog="fjson", description="parse json files")
    parser.add_argument("file", help="json file to parse, or - for stdin")
    args = parser.parse_args()

    if args.file == "-":
        content = sys.stdin.read()
    else:
        try:
            with open(args.file) as f:
                content = f.read()
        except FileNotFoundError:
            print(f"fjson: {args.file}: no such file", file=sys.stderr)
            sys.exit(1)
        except IsADirectoryError:
            print(f"fjson: {args.file}: is a directory", file=sys.stderr)
            sys.exit(1)

    try:
        f = FJson.__new__(FJson)
        f.file = io.StringIO(content)
        FJson.as_py(f.open())
    except ValueError as e:
        print(f"fjson: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
