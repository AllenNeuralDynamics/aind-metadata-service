"""EMAPA terms for the mouse anatomy used by the mappers.

Accessing an attribute on aind_data_schema_models' MouseAnatomy classes makes
a blocking HTTP request to the EBI OLS API every time. EMAPA ids don't change,
so the terms used here are defined directly instead.
"""

from aind_data_schema_models.mouse_anatomy import MouseAnatomyModel
from aind_data_schema_models.registries import Registry


def _emapa_term(name: str, emapa_id: str) -> MouseAnatomyModel:
    """MouseAnatomyModel for an EMAPA term."""
    return MouseAnatomyModel(
        name=name, registry=Registry.EMAPA, registry_identifier=emapa_id
    )


FRONTONASAL_SUTURE = _emapa_term("frontonasal suture", "35359")

# Keyed by InjectionTargets attribute name
INJECTION_TARGETS = {
    "INTRAPERITONEAL": _emapa_term("peritoneal cavity", "16138"),
    "RETRO_ORBITAL": _emapa_term("venous sinus", "37025"),
}


def get_injection_target(attribute: str) -> MouseAnatomyModel:
    """
    Equivalent of getattr(InjectionTargets, attribute), without the EMAPA
    lookup.

    Parameters
    ----------
    attribute : str
      An InjectionTargets attribute, e.g. "RETRO_ORBITAL"

    Returns
    -------
    MouseAnatomyModel

    """
    return INJECTION_TARGETS[attribute]
