"""Tests mapper utils."""

import unittest

from pydantic import BaseModel

from aind_metadata_service_server.mappers.utils import validate_or_construct


class _Model(BaseModel):
    """Model with one required field."""

    name: str
    count: int = 1


class TestValidateOrConstruct(unittest.TestCase):
    """Tests validate_or_construct"""

    def test_valid(self):
        """Valid data is validated and defaults are filled."""
        model = validate_or_construct(_Model, name="a")
        self.assertEqual(model.count, 1)

    def test_invalid_falls_back(self):
        """Invalid data is constructed; missing required fields are None."""
        model = validate_or_construct(_Model, count="x")
        self.assertEqual(model.count, "x")
        self.assertIsNone(model.name)


if __name__ == "__main__":
    unittest.main()
