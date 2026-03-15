"""
https://www.json.org/json-en.html
"""

from contextlib import suppress
import json
import re
from typing import Generator, TextIO, cast

Json = str | int | float | bool | None | list["Json"] | dict[str, "Json"]

# todo: ugly, i feel like this could be elegant
def parse_file(f: TextIO, *, chunk_size: int = 4096, buf_limit: int = 0) -> Json:
    result: list[Json] = []

    def sink() -> Generator[None, str, None]:
        result.append((yield from parse()))

    s = sink()
    next(s)
    lexer = lex(s, buf_limit=buf_limit)
    next(lexer)

    with suppress(StopIteration):
        for chunk in iter(lambda: f.read(chunk_size), ""):
            lexer.send(chunk)
        lexer.send("")

    if not result:
        raise ValueError("could not parse json")
    return result[0]

# per claude: "\\u[0-9a-fA-F]{4}" doesnt handle surrogate pairs \uD800-\uDFFF. dont care
LEXEME_PAT = re.compile(r'[{}[\],:]|"([^"\\\x00-\x1f]|\\["\\/bfnrt]|\\u[0-9a-fA-F]{4})*"|[-0-9][0-9\.eE\+\-]*|true|false|null')
WHITESPACE_PAT = re.compile(r"[ \n\r\t]+")

UNARY_LEXEMES = set("{}[],:")

# todo: forward (line, col)
def lex(parser: Generator[None, str, Json], *, buf_limit: int = 0) -> Generator[None, str, None]:
    buf = ""
    pos = 0
    while True:
        # read a chunk
        try:
            data: str = (yield)
        except GeneratorExit:
            data = ""

        if not data:
            return

        buf += data

        # skip whitespace
        if match := WHITESPACE_PAT.match(buf, pos):
            pos = match.end()

        # try to read lexemes until chunk is exhausted
        while match := LEXEME_PAT.match(buf, pos):
            lexeme = match.group()
            if lexeme not in UNARY_LEXEMES:
                # read chunks until eof or lexeme terminates
                while match.end() == len(buf):
                    try:
                        data = (yield)
                    except GeneratorExit:
                        data = ""

                    if not data:
                        pos = match.end()
                        with suppress(StopIteration):
                            parser.send(lexeme)
                        return

                    buf += data

                    # guaranteed to find a match
                    match = cast(re.Match[str], LEXEME_PAT.match(buf, pos))
                    lexeme = match.group()

            pos = match.end()
            try:
                parser.send(lexeme)
            except StopIteration:
                return

            # skip whitespace
            if match := WHITESPACE_PAT.match(buf, pos):
                pos = match.end()

            # opportunistically truncate buf
            if pos > 0 and (pos == len(buf) or buf_limit and len(buf) >= buf_limit):
                buf = buf[pos:]
                pos = 0


def parse() -> Generator[None, str, Json]:
    lexeme = (yield)
    return (yield from parse_value(lexeme))

# todo: convert to stack-based to avoid stack overflow
#       while parsing deeply nested json (for now, live
#       with wishful thinking that no one is insane)
def parse_value(lexeme: str) -> Generator[None, str, Json]:
    match lexeme:
        case "{":
            return (yield from parse_object())

        case "[":
            return (yield from parse_array())

        case "true":
            return True

        case "false":
            return False

        case "null":
            return None

        case string if lexeme.startswith('"'):
            return parse_string(string)

        case number if number[0] in "-0123456789":
            return parse_number(number)

        case _:
            raise ValueError(f'expected value, got "{lexeme}"')

def parse_object() -> Generator[None, str, dict[str, Json]]:
    obj: dict[str, Json] = {}

    if (lexeme := (yield)) == "}":
        return obj

    while True:
        key = parse_string(lexeme)

        if (colon := (yield)) != ":":
            raise ValueError(f'expected ":", got "{colon}"')

        lexeme = (yield)
        obj[key] = (yield from parse_value(lexeme))

        match lexeme := (yield):
            case "}":
                return obj

            case bad if lexeme != ",":
                raise ValueError(f'expected "," or "}}", got "{bad}"')

        lexeme = (yield)

def parse_array() -> Generator[None, str, list[Json]]:
    arr: list[Json] = []

    if (lexeme := (yield)) == "]":
        return arr

    while True:
        arr.append((yield from parse_value(lexeme)))

        match lexeme := (yield):
            case "]":
                return arr

            case bad if lexeme != ",":
                raise ValueError(f'expected "," or "]", got "{bad}"')

        lexeme = (yield)


def parse_string(string: str) -> str:
    if not string.startswith('"'):
        raise ValueError(f'expected string, got "{string}"')
    try:
        return json.loads(string)
    except json.JSONDecodeError:
        raise ValueError(f'expected string, got "{string}"')

def parse_number(number: str) -> int | float:
    try:
        return json.loads(number)
    except json.JSONDecodeError:
        raise ValueError(f'expected number, got "{number}"')
