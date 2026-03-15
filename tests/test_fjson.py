import pytest
import io
from src.fjson.parser import FJson


class TestFJsonBasics:
    def test_parse_string(self):
        f = FJson(io.StringIO('"hello"'))
        assert f.open() == "hello"

    def test_parse_string_escapes(self):
        f = FJson(io.StringIO('"hello\\nworld"'))
        assert f.open() == "hello\nworld"

    def test_parse_number_int(self):
        f = FJson(io.StringIO("42"))
        assert f.open() == 42

    def test_parse_number_float(self):
        f = FJson(io.StringIO("3.14"))
        assert f.open() == 3.14

    def test_parse_true(self):
        f = FJson(io.StringIO("true"))
        assert f.open() is True

    def test_parse_false(self):
        f = FJson(io.StringIO("false"))
        assert f.open() is False

    def test_parse_null(self):
        f = FJson(io.StringIO("null"))
        assert f.open() is None


class TestFJsonContainers:
    def test_empty_object(self):
        f = FJson(io.StringIO("{}"))
        obj = f.open()
        assert isinstance(obj, FJson.Object)

    def test_empty_array(self):
        f = FJson(io.StringIO("[]"))
        arr = f.open()
        assert isinstance(arr, FJson.Array)


class TestFJsonObject:
    def test_object_getitem(self):
        f = FJson(io.StringIO('{"key": "value"}'))
        obj = f.open()
        assert obj["key"] == "value"

    def test_object_getitem_nested(self):
        f = FJson(io.StringIO('{"a": {"b": "c"}}'))
        obj = f.open()
        assert obj["a"]["b"] == "c"

    def test_object_keys(self):
        f = FJson(io.StringIO('{"a": 1, "b": 2}'))
        obj = f.open()
        assert list(obj.keys()) == ["a", "b"]

    def test_object_values(self):
        f = FJson(io.StringIO('{"a": 1, "b": 2}'))
        obj = f.open()
        assert list(obj.values()) == [1, 2]

    def test_object_items(self):
        f = FJson(io.StringIO('{"a": 1, "b": 2}'))
        obj = f.open()
        assert list(obj.items()) == [("a", 1), ("b", 2)]

    def test_object_as_dict(self):
        f = FJson(io.StringIO('{"a": 1, "b": 2}'))
        obj = f.open()
        assert obj.as_dict() == {"a": 1, "b": 2}

    def test_object_invalid_key(self):
        f = FJson(io.StringIO('{"a": 1}'))
        obj = f.open()
        with pytest.raises(KeyError):
            obj["nonexistent"]

    def test_object_iter(self):
        f = FJson(io.StringIO('{"a": 1, "b": 2}'))
        obj = f.open()
        assert list(obj) == ["a", "b"]


class TestFJsonArray:
    def test_array_getitem(self):
        f = FJson(io.StringIO("[1, 2, 3]"))
        arr = f.open()
        assert arr[0] == 1
        assert arr[1] == 2
        assert arr[2] == 3

    def test_array_getitem_nested(self):
        f = FJson(io.StringIO("[[1, 2], [3, 4]]"))
        arr = f.open()
        assert arr[0][1] == 2

    def test_array_iter(self):
        f = FJson(io.StringIO("[1, 2, 3]"))
        arr = f.open()
        assert list(arr) == [1, 2, 3]

    def test_array_as_list(self):
        f = FJson(io.StringIO("[1, 2, 3]"))
        arr = f.open()
        assert arr.as_list() == [1, 2, 3]

    def test_array_invalid_index(self):
        f = FJson(io.StringIO("[1, 2]"))
        arr = f.open()
        with pytest.raises(IndexError):
            arr[99]


class TestFJsonMaterialization:
    def test_as_py_object(self):
        f = FJson(io.StringIO('{"a": {"b": 1}}'))
        obj = f.open()
        assert FJson.as_py(obj) == {"a": {"b": 1}}

    def test_as_py_array(self):
        f = FJson(io.StringIO("[1, [2, 3]]"))
        arr = f.open()
        assert FJson.as_py(arr) == [1, [2, 3]]

    def test_as_py_primitives(self):
        assert FJson.as_py("string") == "string"
        assert FJson.as_py(42) == 42
        assert FJson.as_py(True) is True
        assert FJson.as_py(None) is None


class TestFJsonWhitespace:
    def test_whitespace_before_value(self):
        f = FJson(io.StringIO('  {"a": 1}'))
        obj = f.open()
        assert obj["a"] == 1

    def test_whitespace_between_values(self):
        f = FJson(io.StringIO('{"a": 1 , "b": 2}'))
        obj = f.open()
        assert obj.as_dict() == {"a": 1, "b": 2}


class TestFJsonErrors:
    def test_unclosed_string(self):
        f = FJson(io.StringIO('"unclosed'))
        with pytest.raises(ValueError):
            f.open()

    def test_invalid_number(self):
        f = FJson(io.StringIO("1.2.3"))
        with pytest.raises(ValueError):
            f.open()

    def test_invalid_object(self):
        f = FJson(io.StringIO('{"a": }'))
        with pytest.raises(ValueError):
            f.open()

    def test_invalid_array(self):
        f = FJson(io.StringIO("[1,]"))
        with pytest.raises(ValueError):
            f.open()


class TestFJsonContextManager:
    def test_context_manager(self):
        with FJson(io.StringIO('{"a": 1}')) as obj:
            assert obj["a"] == 1
