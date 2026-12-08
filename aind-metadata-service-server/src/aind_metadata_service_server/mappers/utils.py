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
        # Set missing required fields to None so serialization is complete
        missing = {
            name: None
            for name, field in model_cls.model_fields.items()
            if field.is_required() and name not in kwargs
        }
        return model_cls.model_construct(**missing, **kwargs)
