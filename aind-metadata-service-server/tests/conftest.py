"""Set up fixtures to be used across all test modules."""

import json
import os
from pathlib import Path
from typing import Any, Generator
from unittest.mock import AsyncMock, patch

import orcid_service_async_client.exceptions
import pytest
from aind_dataverse_service_async_client import (
    FundingModel,
    HistologyModel,
    SmartSpimImagingModel,
)
from aind_smartsheet_service_async_client.models import ExaSPIMInfo
from aind_tars_service_async_client import (
    Alias,
    PrepLotData,
    ViralPrep,
    VirusData,
)
from fastapi.testclient import TestClient
from orcid_service_async_client import OrcidId
from pytest_mock import MockFixture
from starlette.responses import JSONResponse

from aind_metadata_service_server.sessions import (
    get_aind_data_schema_v1_session,
)

# aind-data-schema warns at import about its DEPTH axes and Field extras
with (
    pytest.warns(DeprecationWarning, match="DEPTH axis"),
    pytest.warns(DeprecationWarning, match="extra keyword arguments"),
    patch(
        "aind_data_schema_models.mouse_anatomy.get_emapa_id",
        side_effect={"frontonasal suture": "35359"}.get,
    ),
):
    from aind_metadata_service_server.main import app

RESOURCES_DIR = Path(os.path.dirname(os.path.realpath(__file__))) / "resources"


@pytest.fixture()
def mock_proxy(mocker: MockFixture) -> AsyncMock:
    """Mock the proxy method."""
    mock_response = JSONResponse({"message": "Success"})
    mock_response.status_code = 200
    mock_proxy.return_value = mock_response
    mock_get = mocker.patch(
        "aind_metadata_service_server.routes.v1_proxy.proxy"
    )
    mock_get.return_value = mock_response
    return mock_get


@pytest.fixture(scope="session")
def client() -> Generator[TestClient, Any, None]:
    """Creating a client for testing purposes."""

    def override_get_v1_session():
        """Override standard session with the one for tests."""
        yield AsyncMock()

    app.dependency_overrides[get_aind_data_schema_v1_session] = (
        override_get_v1_session
    )
    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()


@pytest.fixture()
def mock_tars_prep_lot_230929():
    """Fixture for TARS prep lot 230929-12."""
    return PrepLotData(
        lot="230929-12",
        viral_prep=ViralPrep(
            virus=VirusData(aliases=[Alias(is_preferred=True, name="v_123")])
        ),
    )


@pytest.fixture()
def mock_tars_virus_v123():
    """Fixture for TARS virus v_123."""
    return VirusData(aliases=[Alias(is_preferred=True, name="v_123")])


@pytest.fixture()
def mock_dataverse_funding(mocker):
    """Mock response to dataverse_funding request."""
    with open(RESOURCES_DIR / "dataverse" / "funding_response.json", "r") as f:
        response = json.load(f)
    mocked_func = mocker.patch(
        "aind_dataverse_service_async_client.DefaultApi.get_funding",
        return_value=[FundingModel.model_validate(r) for r in response],
    )
    return mocked_func


@pytest.fixture()
def mock_dataverse_water_restriction(mocker):
    """Mock response to dataverse_funding request."""
    with open(
        RESOURCES_DIR / "dataverse" / "water_restriction_response.json", "r"
    ) as f:
        response = json.load(f)

    def _dynamic_response(mouse_id, *args, **kwargs):
        """Create a dynamic response."""
        dv_response = [row for row in response if row["mouse_id"] == mouse_id]
        return dv_response

    return mocker.patch(
        "aind_dataverse_service_async_client.DefaultApi.get_water_restriction",
        side_effect=_dynamic_response,
    )


@pytest.fixture()
def mock_dataverse_histology(mocker):
    """Mock response to dataverse histology request."""
    with open(
        RESOURCES_DIR / "dataverse" / "histology_response.json", "r"
    ) as f:
        response = json.load(f)
    return mocker.patch(
        "aind_dataverse_service_async_client.DefaultApi.get_histology",
        return_value=[HistologyModel.model_validate(r) for r in response],
    )


@pytest.fixture()
def mock_dataverse_smartspim_imaging(mocker):
    """Mock response to dataverse smartspim imaging request."""
    with open(
        RESOURCES_DIR / "dataverse" / "smartspim_imaging_response.json", "r"
    ) as f:
        response = json.load(f)
    return mocker.patch(
        "aind_dataverse_service_async_client.DefaultApi"
        ".get_smartspim_imaging",
        return_value=[
            SmartSpimImagingModel.model_validate(r) for r in response
        ],
    )


@pytest.fixture()
def mock_orcid(mocker):
    """Mock response from orcid server."""

    def _dynamic_response(name, *args, **kwargs):
        """Create a dynamic response."""
        if "Person T" in name:
            return OrcidId(orcid="1")
        else:
            raise orcid_service_async_client.exceptions.NotFoundException

    return mocker.patch(
        "orcid_service_async_client.DefaultApi.get_orcid",
        side_effect=_dynamic_response,
    )


@pytest.fixture()
def mock_smartsheet_exaspim_info():
    """Fixture for Smartsheet ExaSPIM info."""
    exaspim_data = {
        "mouse_tracker_info": [
            {
                "num": 1,
                "sample_name": "Test Sample",
                "virus_mix_total_volume_injected_ro_ul": "100",
                "virus1_injection_date": "2023-03-31",
                "virus1": "Test Virus",
                "virus1_id": "V123",
                "virus1_stock_titer_gc_ml": "1.35E+14",
            }
        ],
        "sample_tracking_info": [
            {
                "sample": "822178",
                "processing_lead": "Test Experimenter",
                "status": "Imaged",
                "dcm_delipidation_start": "2023-07-20",
                "sbip_delipidation_end": "2023-08-14",
            }
        ],
        "imaging_queue_info": [
            {
                "sample": "822178",
                "imaging_start_date": "2024-01-08",
                "microscope": "ExaSPIM",
            }
        ],
        "qc_sheet_info": [],
    }
    return ExaSPIMInfo.model_validate(exaspim_data)


@pytest.fixture(autouse=False)
def mock_emapa_api():
    """
    Fixture to mock the EMAPA ontology API calls.

    This prevents tests from making actual HTTP requests to the external
    EMAPA ontology service, which can fail if the service is down.

    The fixture mocks common anatomical structures used in injection targets.
    """

    def mock_search(class_name):
        """Mock responses for common anatomical structures."""
        emapa_responses = {
            "peritoneal cavity": [
                {
                    "iri": "http://purl.obolibrary.org/obo/EMAPA_16246",
                    "label": "peritoneal cavity",
                }
            ],
            "venous sinus": [
                {
                    "iri": "http://purl.obolibrary.org/obo/EMAPA_17180",
                    "label": "venous sinus",
                }
            ],
            "frontonasal suture": [
                {
                    "iri": "http://purl.obolibrary.org/obo/EMAPA_35359",
                    "label": "frontonasal suture",
                }
            ],
        }
        return emapa_responses.get(class_name, [])

    with patch(
        "aind_data_schema_models.mouse_anatomy.search_emapa_exact_match",
        side_effect=mock_search,
    ) as mock:
        yield mock
