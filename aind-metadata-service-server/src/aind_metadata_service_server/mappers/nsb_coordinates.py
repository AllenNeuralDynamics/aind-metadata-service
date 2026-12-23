"""Shared stereotaxic conventions for NSB procedures."""

from decimal import Decimal
from enum import Enum

from aind_data_schema.components.coordinates import Rotation
from aind_data_schema_models.coordinates import AnatomicalRelative
from aind_data_schema_models.units import AngleUnit


def hemisphere_from_ml(
    ml: float | Decimal | None, recorded: Enum | None = None
) -> AnatomicalRelative | None:
    """Use signed ML, retaining the recorded side if ML is absent or zero."""
    if ml is not None and ml != 0:
        return AnatomicalRelative.LEFT if ml < 0 else AnatomicalRelative.RIGHT
    if recorded is not None and recorded.name in ("LEFT", "RIGHT"):
        return AnatomicalRelative[recorded.name]
    return None


def outward_rotation(
    angle: float | Decimal, ml: float | Decimal | None
) -> Rotation:
    """Rotate away from the midline, preserving the input sign if unknown."""
    side = hemisphere_from_ml(ml)
    degrees = float(angle)
    if side == AnatomicalRelative.LEFT:
        degrees = -abs(degrees)
    elif side == AnatomicalRelative.RIGHT:
        degrees = abs(degrees)
    return Rotation(angles=[degrees, 0, 0], angles_unit=AngleUnit.DEG)
