"""Tests EMAPA terms"""

import pytest
from aind_data_schema_models.mouse_anatomy import (
    InjectionTargets,
    MouseAnatomy,
    MouseAnatomyModel,
)
from aind_data_schema_models.registries import Registry

from aind_metadata_service_server.mappers.emapa import (
    FRONTONASAL_SUTURE,
    get_injection_target,
)


class TestEmapa:
    """Tests for the EMAPA terms."""

    def test_get_injection_target(self):
        """Tests injection targets have the expected EMAPA ids."""
        expected = {
            "INTRAPERITONEAL": ("peritoneal cavity", "16138"),
            "RETRO_ORBITAL": ("venous sinus", "37025"),
        }
        for attribute, (name, emapa_id) in expected.items():
            assert get_injection_target(attribute) == MouseAnatomyModel(
                name=name,
                registry=Registry.EMAPA,
                registry_identifier=emapa_id,
            )
            # Reading __dict__ gives the library's name without a lookup
            assert name == InjectionTargets.__dict__[attribute]

    def test_frontonasal_suture(self):
        """Tests the frontonasal suture has the expected EMAPA id."""
        assert FRONTONASAL_SUTURE == MouseAnatomyModel(
            name="frontonasal suture",
            registry=Registry.EMAPA,
            registry_identifier="35359",
        )
        assert (
            FRONTONASAL_SUTURE.name
            == MouseAnatomy.__dict__["FRONTONASAL_SUTURE"]
        )

    def test_unknown_injection_target_raises(self):
        """Tests an injection target without an EMAPA id raises."""
        with pytest.raises(KeyError):
            get_injection_target("SUBCUTANEOUS")
