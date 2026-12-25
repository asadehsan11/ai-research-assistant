"""Only well-formed IDs from the browser are accepted."""
import pytest

from src.visitor import is_valid_id


def test_random_ids_are_accepted():
    assert is_valid_id("0123456789abcdef" * 2)


@pytest.mark.parametrize("value", [None, "", "abc", "g" * 32, "a" * 33, "a" * 32 + "\n", 5])
def test_anything_else_is_rejected(value):
    assert not is_valid_id(value)
