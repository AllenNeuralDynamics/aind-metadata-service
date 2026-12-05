"""Helpers shared by the mappers."""

from typing import Type, TypeVar

from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)


def validate_or_construct(model_cls: Type[T], **kwargs) -> T:
    """Validate the model, or construct it without validation if invalid."""
    try:
        return model_cls.model_validate(kwargs)
    except (ValidationError, AttributeError, KeyError):
        # Schema validators can raise non-pydantic errors on partial data
        return model_cls.model_construct(**kwargs)
