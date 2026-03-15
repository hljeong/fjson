"""
https://www.json.org/json-en.html
"""

from __future__ import annotations

from enum import Enum
import json
from typing import Iterator, Literal, TextIO, TypeAlias

JsonValue = str | int | float | bool | None | list["JsonValue"] | dict[str, "JsonValue"]

class FJson:
    class ValueType(Enum):
        STRING = 0
        NUMBER = 1
        TRUE = 2
        FALSE = 3
        NULL = 4
        ARRAY = 5
        OBJECT = 6

    class Object:
        def __init__(self, fjson: FJson, pos: int):
            self.fjson = fjson
            self.pos = pos

        def _walk(self) -> Iterator[tuple[int, int]]:
            self.fjson.file.seek(self.pos)
            self.fjson.file.read(1)  # guaranteed to be "{"
            self.fjson._skip_whitespace()

            if self.fjson._peek() == "}":
                return

            while True:
                key_pos = self.fjson.file.tell()
                self.fjson._skip_string()
                self.fjson._skip_whitespace()

                if self.fjson.file.read(1) != ":":
                    raise self.fjson._error('expected ":"')
                self.fjson._skip_whitespace()

                value_pos = self.fjson.file.tell()
                self.fjson._skip_value()
                self.fjson._skip_whitespace()

                pos = self.fjson.file.tell()
                yield key_pos, value_pos
                self.fjson.file.seek(pos)

                if (ch := self.fjson.file.read(1)) == "}":
                    return
                if ch != ",": raise self.fjson._error('expected "," or "}"', eof=not ch)
                self.fjson._skip_whitespace()

        def __iter__(self) -> Iterator[str]:
            yield from self.keys()

        def keys(self) -> Iterator[str]:
            for key_pos, _ in self._walk():
                self.fjson.file.seek(key_pos)
                key = self.fjson._parse_string()

                yield key

        def values(self) -> Iterator[FJson.Value]:
            for _, value_pos in self._walk():
                self.fjson.file.seek(value_pos)
                value = self.fjson._parse_value()

                yield value

        def items(self) -> Iterator[tuple[str, FJson.Value]]:
            for key_pos, value_pos in self._walk():
                self.fjson.file.seek(key_pos)
                key = self.fjson._parse_string()

                self.fjson.file.seek(value_pos)
                value = self.fjson._parse_value()

                yield key, value

        def __getitem__(self, key: str) -> FJson.Value:
            for key_pos, value_pos in self._walk():
                self.fjson.file.seek(key_pos)
                if key == self.fjson._parse_string():
                    self.fjson.file.seek(value_pos)
                    return self.fjson._parse_value()

            raise KeyError(f"invalid key: {key}")

        def as_dict(self) -> dict[str, JsonValue]:
            return {key: FJson.as_py(value) for key, value in self.items()}

    class Array:
        def __init__(self, fjson: FJson, pos: int):
            self.fjson = fjson
            self.pos = pos

        def _walk(self) -> Iterator[int]:
            self.fjson.file.seek(self.pos)
            self.fjson.file.read(1)  # guaranteed to be "["
            self.fjson._skip_whitespace()

            if self.fjson._peek() == "]":
                return

            while True:
                value_pos = self.fjson.file.tell()
                self.fjson._skip_value()
                self.fjson._skip_whitespace()

                pos = self.fjson.file.tell()
                yield value_pos
                self.fjson.file.seek(pos)

                if (ch := self.fjson.file.read(1)) == "]":
                    return
                if ch != ",": raise self.fjson._error('expected "," or "]"', eof=not ch)
                self.fjson._skip_whitespace()

        def __iter__(self) -> Iterator[FJson.Value]:
            for elem_pos in self._walk():
                self.fjson.file.seek(elem_pos)
                yield self.fjson._parse_value()

        def __getitem__(self, idx: int) -> FJson.Value:
            for elem_idx, elem_pos in enumerate(self._walk()):
                if idx == elem_idx:
                    self.fjson.file.seek(elem_pos)
                    return self.fjson._parse_value()

            raise IndexError(f"invalid index: {idx}")

        def as_list(self) -> list[JsonValue]:
            return [FJson.as_py(value) for value in self]

    Value: TypeAlias = str | int | float | bool | None | Array | Object

    def __init__(self, file: TextIO):
        if not file.seekable(): raise ValueError("input is not seekable")
        self.file = file
        self.end = 0

    def __enter__(self) -> FJson.Value:
        return self.open()

    def __exit__(self, *_) -> bool:
        self.close()
        return False

    def open(self) -> FJson.Value:
        self.file.seek(0, 2)
        self.end = self.file.tell()
        self.file.seek(0)

        self._skip_whitespace()

        value = self._parse_value()
        self._skip_whitespace()

        if self.file.read(1) != "":
            raise self._error("expected end of file")

        return value

    def close(self):
        pass

    WINDOW_SIZE = 30

    def _get_line_col(self, pos: int) -> tuple[int, int]:
        self.file.seek(0)
        row = 1
        col = 1
        for _ in range(pos):
            match self.file.read(1):
                case "":
                    col += 1
                    break
                case "\n": row, col = row + 1, 1
                case _: col += 1
        return row, col

    def _get_context(self, pos: int) -> str:
        window = FJson.WINDOW_SIZE
        start = max(0, pos - window)
        self.file.seek(start)

        before_len = pos - start
        after = self.file.read(2 * window + 1)
        after_len = len(after)

        prefix = ""
        pointer_pos = before_len

        for i in range(before_len):
            if after[i] in "\n\r\t":
                pointer_pos += 1

        if start > 0:
            prefix = "... "
            pointer_pos += 4

        suffix = "" if after_len <= 2 * window else " ..."

        content = prefix + after[:2 * window] + suffix
        content = content.replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t")

        return f"| {content}\n| {'^':>{pointer_pos + 1}}"

    def _error(self, msg: str, *, pos: int | None = None, eof: bool = False) -> ValueError:
        if pos is None:
            pos = self.file.tell()
            if not eof:
                pos = max(0, pos - 1)
        row, col = self._get_line_col(pos)
        context = self._get_context(pos)
        return ValueError(f"row {row} col {col}\n{context} {msg}")

    def _peek(self) -> str | None:
        pos = self.file.tell()
        ch = self.file.read(1)
        if ch == "": return None
        self.file.seek(pos)
        return ch

    def _lookahead(self) -> FJson.ValueType:
        match self._peek():
            case '"': return FJson.ValueType.STRING
            case ch if ch and ch in "-0123456789": return FJson.ValueType.NUMBER
            case "t": return FJson.ValueType.TRUE
            case "f": return FJson.ValueType.FALSE
            case "n": return FJson.ValueType.NULL
            case "[": return FJson.ValueType.ARRAY
            case "{": return FJson.ValueType.OBJECT
            case _: raise self._error('expected value', pos=self.file.tell())

    WHITESPACE = frozenset(" \n\r\t")

    def _skip_whitespace(self):
        while True:
            pos = self.file.tell()
            ch = self.file.read(1)
            if ch not in FJson.WHITESPACE:
                if ch: self.file.seek(pos)
                break

    def _parse_value(self) -> FJson.Value:
        match self._lookahead():
            case FJson.ValueType.STRING: return self._parse_string()
            case FJson.ValueType.NUMBER: return self._parse_number()
            case FJson.ValueType.TRUE: return self._parse_true()
            case FJson.ValueType.FALSE: return self._parse_false()
            case FJson.ValueType.NULL: return self._parse_null()
            case FJson.ValueType.ARRAY: return self._parse_array()
            case FJson.ValueType.OBJECT: return self._parse_object()
            case _: raise AssertionError("unreachable")

    def _parse_string(self) -> str:
        start_pos = self.file.tell()
        buf = self.file.read(1)  # guaranteed to be '"'
        while True:
            match ch := self.file.read(1):
                case "\\":
                    buf += ch
                    buf += self.file.read(1)  # skip escaped char

                case '"':
                    try:
                        return json.loads(buf + '"')
                    except json.JSONDecodeError:
                        raise self._error("expected string", pos=start_pos)

                case "": raise self._error("unterminated string", pos=start_pos)
                case _: buf += ch

    NUMBER_CHARS = frozenset( "-+.eE0123456789")

    def _parse_number(self) -> int | float:
        start_pos = self.file.tell()
        buf = ""
        while True:
            pos = self.file.tell()
            ch = self.file.read(1)
            if ch not in FJson.NUMBER_CHARS:
                if ch: self.file.seek(pos)
                try:
                    return json.loads(buf)
                except json.JSONDecodeError:
                    raise self._error("expected number", pos=start_pos)
            buf += ch

    LITERAL_FOLLOW = frozenset(",]} \n\r\t")

    def _parse_literal(self, literal: str):
        start_pos = self.file.tell()
        data = self.file.read(len(literal))
        follow = self._peek()
        if data != literal or (follow is not None and follow not in FJson.LITERAL_FOLLOW):
            raise self._error(f'expected "{literal}"', pos=start_pos)

    def _parse_true(self) -> Literal[True]:
        self._parse_literal("true")
        return True

    def _parse_false(self) -> Literal[False]:
        self._parse_literal("false")
        return False

    def _parse_null(self) -> Literal[None]:
        self._parse_literal("null")
        return None

    def _parse_array(self) -> FJson.Array:
        arr = FJson.Array(self, self.file.tell())
        self._skip_array()
        return arr

    def _parse_object(self) -> FJson.Object:
        obj = FJson.Object(self, self.file.tell())
        self._skip_object()
        return obj

    def _skip_value(self):
        match self._lookahead():
            case FJson.ValueType.STRING: self._skip_string()
            case FJson.ValueType.NUMBER: self._skip_number()
            case FJson.ValueType.TRUE: self._skip_true()
            case FJson.ValueType.FALSE: self._skip_false()
            case FJson.ValueType.NULL: self._skip_null()
            case FJson.ValueType.ARRAY: self._skip_array()
            case FJson.ValueType.OBJECT: self._skip_object()

    def _skip_string(self):
        start_pos = self.file.tell()
        self.file.read(1)  # guaranteed to be '"'
        while True:
            match self.file.read(1):
                case "\\": self.file.read(1)  # skip escaped char
                case '"': return
                case "": raise self._error("unterminated string", pos=start_pos)

    def _skip_number(self):
        while True:
            pos = self.file.tell()
            ch = self.file.read(1)
            if ch not in FJson.NUMBER_CHARS:
                if ch: self.file.seek(pos)
                return

    def _skip_true(self):
        self._parse_literal("true")

    def _skip_false(self):
        self._parse_literal("false")

    def _skip_null(self):
        self._parse_literal("null")

    def _skip_array(self):
        self.file.read(1)  # guaranteed to be "["
        self._skip_whitespace()

        if self._peek() == "]":
            self.file.read(1)
            return

        while True:
            self._skip_value()
            self._skip_whitespace()

            ch = self.file.read(1)
            if ch == "]": return
            if ch != ",": raise self._error('expected "," or "]"', eof=not ch)
            self._skip_whitespace()

    def _skip_object(self):
        self.file.read(1)  # guaranteed to be "{"
        self._skip_whitespace()

        if self._peek() == "}":
            self.file.read(1)
            return

        while True:
            self._skip_string()
            self._skip_whitespace()

            if self.file.read(1) != ':': raise self._error('expected ":"')
            self._skip_whitespace()

            self._skip_value()
            self._skip_whitespace()

            ch = self.file.read(1)
            if ch == "}": return
            if ch != ",": raise self._error('expected "," or "}"', eof=not ch)
            self._skip_whitespace()

    @staticmethod
    def as_py(value: FJson.Value) -> JsonValue:
        match value:
            case FJson.Object(): return value.as_dict()
            case FJson.Array(): return value.as_list()
            # match bool first since it is a subclass of int
            case bool() | str() | int() | float() | None: return value
            case _: raise AssertionError("unreachable")
