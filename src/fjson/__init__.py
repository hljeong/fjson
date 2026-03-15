"""
https://www.json.org/json-en.html
"""

from __future__ import annotations

from enum import Enum
import json
import re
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

        def walk(self) -> Iterator[tuple[int, int]]:
            self.fjson.file.seek(self.pos)
            self.fjson.file.read(1)  # guaranteed to be "{"
            self.fjson.skip_whitespace()

            if self.fjson.peek() == "}":
                return

            while True:
                key_pos = self.fjson.file.tell()
                self.fjson.skip_string()
                self.fjson.skip_whitespace()

                if self.fjson.file.read(1) != ":":
                    # todo: more descriptive error
                    raise ValueError('expected ":"')
                self.fjson.skip_whitespace()

                value_pos = self.fjson.file.tell()
                self.fjson.skip_value()
                self.fjson.skip_whitespace()

                pos = self.fjson.file.tell()
                yield key_pos, value_pos
                self.fjson.file.seek(pos)

                if (ch := self.fjson.file.read(1)) == "}":
                    return
                # todo: more descriptive error
                if ch != ",": raise ValueError('expected ","')
                self.fjson.skip_whitespace()

        def __iter__(self) -> Iterator[str]:
            yield from self.keys()

        def keys(self) -> Iterator[str]:
            for key_pos, _ in self.walk():
                self.fjson.file.seek(key_pos)
                key = self.fjson.parse_string()

                yield key

        def values(self) -> Iterator[FJson.Value]:
            for _, value_pos in self.walk():
                self.fjson.file.seek(value_pos)
                value = self.fjson.parse_value()

                yield value

        def items(self) -> Iterator[tuple[str, FJson.Value]]:
            for key_pos, value_pos in self.walk():
                self.fjson.file.seek(key_pos)
                key = self.fjson.parse_string()

                self.fjson.file.seek(value_pos)
                value = self.fjson.parse_value()

                yield key, value

        def __getitem__(self, key: str) -> FJson.Value:
            for key_pos, value_pos in self.walk():
                self.fjson.file.seek(key_pos)
                if key == self.fjson.parse_string():
                    self.fjson.file.seek(value_pos)
                    return self.fjson.parse_value()

            raise KeyError(f"invalid key: {key}")

        def as_dict(self) -> dict[str, JsonValue]:
            return {key: FJson.as_py(value) for key, value in self.items()}

    class Array:
        def __init__(self, fjson: FJson, pos: int):
            self.fjson = fjson
            self.pos = pos

        def walk(self) -> Iterator[int]:
            self.fjson.file.seek(self.pos)
            self.fjson.file.read(1)  # guaranteed to be "["
            self.fjson.skip_whitespace()

            if self.fjson.peek() == "]":
                return

            while True:
                value_pos = self.fjson.file.tell()
                self.fjson.skip_value()
                self.fjson.skip_whitespace()

                pos = self.fjson.file.tell()
                yield value_pos
                self.fjson.file.seek(pos)

                if (ch := self.fjson.file.read(1)) == "]":
                    return
                # todo: more descriptive error
                if ch != ",": raise ValueError('expected ","')
                self.fjson.skip_whitespace()

        def __iter__(self) -> Iterator[FJson.Value]:
            for elem_pos in self.walk():
                self.fjson.file.seek(elem_pos)
                yield self.fjson.parse_value()

        def __getitem__(self, idx: int) -> FJson.Value:
            for elem_idx, elem_pos in enumerate(self.walk()):
                if idx == elem_idx:
                    self.fjson.file.seek(elem_pos)
                    return self.fjson.parse_value()

            raise IndexError(f"invalid index: {idx}")

        def as_list(self) -> list[JsonValue]:
            return [FJson.as_py(value) for value in self]

    Value: TypeAlias = str | int | float | bool | None | Array | Object

    def __init__(self, file: TextIO):
        if not file.seekable(): raise ValueError("input is not seekable")
        self.file = file

    def __enter__(self) -> FJson.Value:
        return self.open()

    def __exit__(self, *_) -> bool:
        self.close()
        return False

    def open(self) -> FJson.Value:
        self.file.seek(0)
        self.skip_whitespace()
        return self.parse_value()

    def close(self):
        pass

    def peek(self) -> str | None:
        pos = self.file.tell()
        ch = self.file.read(1)
        if ch == "": return None
        self.file.seek(pos)
        return ch

    def lookahead(self) -> FJson.ValueType:
        match self.peek():
            case '"': return FJson.ValueType.STRING
            case ch if ch and ch in "-0123456789": return FJson.ValueType.NUMBER
            case "t": return FJson.ValueType.TRUE
            case "f": return FJson.ValueType.FALSE
            case "n": return FJson.ValueType.NULL
            case "[": return FJson.ValueType.ARRAY
            case "{": return FJson.ValueType.OBJECT
            # todo: more descriptive error
            case _: raise ValueError(f"expected value at pos {self.file.tell()}")

    WHITESPACE = frozenset(" \n\r\t")

    def skip_whitespace(self):
        while True:
            pos = self.file.tell()
            ch = self.file.read(1)
            if ch not in FJson.WHITESPACE:
                if ch: self.file.seek(pos)
                break

    def parse_value(self) -> FJson.Value:
        match self.lookahead():
            case FJson.ValueType.STRING: return self.parse_string()
            case FJson.ValueType.NUMBER: return self.parse_number()
            case FJson.ValueType.TRUE: return self.parse_true()
            case FJson.ValueType.FALSE: return self.parse_false()
            case FJson.ValueType.NULL: return self.parse_null()
            case FJson.ValueType.ARRAY: return self.parse_array()
            case FJson.ValueType.OBJECT: return self.parse_object()
            case _: raise AssertionError("unreachable")

    def parse_string(self) -> str:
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
                        # todo: fix pos in error msg
                        raise ValueError(f'expected string at pos {self.file.tell()}, got "{buf}"')

                # todo: more descriptive error
                case "": raise ValueError(f"unterminated string at pos {self.file.tell()}")
                case _: buf += ch

    NUMBER_CHARS = frozenset( "-+.eE0123456789")

    def parse_number(self) -> int | float:
        buf = ""
        while True:
            pos = self.file.tell()
            ch = self.file.read(1)
            if ch not in FJson.NUMBER_CHARS:
                if ch: self.file.seek(pos)
                try:
                    return json.loads(buf)
                except json.JSONDecodeError:
                    # todo: more descriptive error
                    raise ValueError(f"expected number at pos {self.file.tell()}, got {buf}")
            buf += ch

    LITERAL_FOLLOW = frozenset(",]} \n\r\t")

    def parse_literal(self, literal: str):
        data = self.file.read(len(literal))
        follow = self.peek()
        if data != literal or (follow is not None and follow not in FJson.LITERAL_FOLLOW):
            # todo: more descriptive error
            raise ValueError(f'expected "{literal}" at pos {self.file.tell()}')

    def parse_true(self) -> Literal[True]:
        self.parse_literal("true")
        return True

    def parse_false(self) -> Literal[False]:
        self.parse_literal("false")
        return False

    def parse_null(self) -> Literal[None]:
        self.parse_literal("null")
        return None

    def parse_array(self) -> FJson.Array:
        arr = FJson.Array(self, self.file.tell())
        self.skip_array()
        return arr

    def parse_object(self) -> FJson.Object:
        obj = FJson.Object(self, self.file.tell())
        self.skip_object()
        return obj

    def skip_value(self):
        match self.lookahead():
            case FJson.ValueType.STRING: self.skip_string()
            case FJson.ValueType.NUMBER: self.skip_number()
            case FJson.ValueType.TRUE: self.skip_true()
            case FJson.ValueType.FALSE: self.skip_false()
            case FJson.ValueType.NULL: self.skip_null()
            case FJson.ValueType.ARRAY: self.skip_array()
            case FJson.ValueType.OBJECT: self.skip_object()

    def skip_string(self):
        self.file.read(1)  # guaranteed to be '"'
        while True:
            match self.file.read(1):
                case "\\": self.file.read(1)  # skip escaped char
                case '"': return
                # todo: more descriptive error
                case "": raise ValueError(f"unterminated string at pos {self.file.tell()}")

    def skip_number(self):
        while True:
            pos = self.file.tell()
            ch = self.file.read(1)
            if ch not in "-+.eE0123456789":
                if ch: self.file.seek(pos)
                return

    def skip_true(self):
        self.parse_literal("true")

    def skip_false(self):
        self.parse_literal("false")

    def skip_null(self):
        self.parse_literal("null")

    def skip_array(self):
        self.file.read(1)  # guaranteed to be "["
        self.skip_whitespace()

        if self.peek() == "]":
            self.file.read(1)
            return

        while True:
            self.skip_value()
            self.skip_whitespace()

            ch = self.file.read(1)
            if ch == "]": return
            # todo: more descriptive error
            if ch != ",": raise ValueError('expected ","')
            self.skip_whitespace()

    def skip_object(self):
        self.file.read(1)  # guaranteed to be "{"
        self.skip_whitespace()

        if self.peek() == "}":
            self.file.read(1)
            return

        while True:
            self.skip_string()
            self.skip_whitespace()

            # todo: more descriptive error
            if self.file.read(1) != ':': raise ValueError('expected ":"')
            self.skip_whitespace()

            self.skip_value()
            self.skip_whitespace()

            ch = self.file.read(1)
            if ch == "}": return
            # todo: more descriptive error
            if ch != ",": raise ValueError('expected ","')
            self.skip_whitespace()

    @staticmethod
    def as_py(value: FJson.Value) -> JsonValue:
        match value:
            case FJson.Object(): return value.as_dict()
            case FJson.Array(): return value.as_list()
            # match bool first since it is a subclass of int
            case bool() | str() | int() | float() | None: return value
            case _: raise AssertionError("unreachable")
