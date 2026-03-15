import io
import pytest

from fjson.parser import parse_file


class TestBasicTypes:
    @pytest.mark.parametrize("s,expected", [
        ("null", None),
        ("true", True),
        ("false", False),
        ("42", 42),
        ("3.14", 3.14),
    ])
    def test_primitives(self, s, expected):
        assert parse_file(io.StringIO(s)) == expected

    def test_string(self):
        assert parse_file(io.StringIO('"hello"')) == "hello"


class TestContainers:
    @pytest.mark.parametrize("s,expected", [
        ("[]", []),
        ("{}", {}),
        ("[1, 2, 3]", [1, 2, 3]),
        ('{"a": 1, "b": 2}', {"a": 1, "b": 2}),
    ])
    def test_simple_containers(self, s, expected):
        assert parse_file(io.StringIO(s)) == expected

    @pytest.mark.parametrize("s,expected", [
        ("[1, [2, [3]]]", [1, [2, [3]]]),
        ('{"a": {"b": {"c": 1}}}', {"a": {"b": {"c": 1}}}),
        ("[1, true, null, \"x\", {\"a\": []}]", [1, True, None, "x", {"a": []}]),
    ])
    def test_nested_containers(self, s, expected):
        assert parse_file(io.StringIO(s)) == expected


class TestChunked:
    @pytest.mark.parametrize("s,expected", [
        ("null", None),
        ("true", True),
        ("false", False),
        ("42", 42),
        ("3.14", 3.14),
        ("[]", []),
        ("{}", {}),
        ("[1, 2, 3]", [1, 2, 3]),
        ('{"a": 1, "b": 2}', {"a": 1, "b": 2}),
    ])
    @pytest.mark.parametrize("chunk_size", [1, 2, 3, 4096])
    def test_chunk_boundaries(self, s, expected, chunk_size):
        assert parse_file(io.StringIO(s), chunk_size=chunk_size) == expected


class TestEdgeCases:
    @pytest.mark.parametrize("s,expected", [
        ('"hello\\nworld"', "hello\nworld"),
        ('"\\t"', "\t"),
        ('"\\r"', "\r"),
        ('"\\\\"', "\\"),
        ('"\\/"', "/"),
        ('"\\b"', "\b"),
        ('"\\f"', "\f"),
        ('"\\u0041"', "A"),
        ('"hello world"', "hello world"),
    ])
    def test_string_escapes(self, s, expected):
        assert parse_file(io.StringIO(s)) == expected

    def test_whitespace(self):
        assert parse_file(io.StringIO("  null  \n\t")) is None
        assert parse_file(io.StringIO("  {  }  ")) == {}


class TestErrors:
    def test_empty_input(self):
        with pytest.raises(ValueError, match="could not parse"):
            parse_file(io.StringIO(""))

    def test_whitespace_only(self):
        with pytest.raises(ValueError, match="could not parse"):
            parse_file(io.StringIO("   \n\t"))

    def test_invalid_token(self):
        with pytest.raises(ValueError, match="could not parse"):
            parse_file(io.StringIO("invalid"))

    def test_unexpected_closing_bracket(self):
        with pytest.raises(ValueError, match="expected value"):
            parse_file(io.StringIO("]"))

    def test_unexpected_closing_brace(self):
        with pytest.raises(ValueError, match="expected value"):
            parse_file(io.StringIO("}"))

    def test_missing_value_in_array(self):
        with pytest.raises(ValueError, match="expected value"):
            parse_file(io.StringIO("[,]"))

    def test_trailing_comma_in_array(self):
        with pytest.raises(ValueError, match="expected.*\\]"):
            parse_file(io.StringIO("[1,]"))

    def test_trailing_comma_in_object(self):
        with pytest.raises(ValueError, match="expected.*}"):
            parse_file(io.StringIO('{"a": 1,}'))

    def test_missing_colon(self):
        with pytest.raises(ValueError, match='expected ":"'):
            parse_file(io.StringIO('{"a" 1}'))

    def test_missing_key_in_object(self):
        with pytest.raises(ValueError, match="expected string"):
            parse_file(io.StringIO("{1: 2}"))

    def test_invalid_number(self):
        with pytest.raises(ValueError, match="expected number"):
            assert parse_file(io.StringIO("01")) == 0

    def test_unclosed_array(self):
        with pytest.raises(ValueError):
            parse_file(io.StringIO("[1, 2"))

    def test_unclosed_object(self):
        with pytest.raises(ValueError):
            parse_file(io.StringIO('{"a": 1'))
