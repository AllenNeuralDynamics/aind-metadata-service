"""Tests procedures route"""

import asyncio
import json
from datetime import datetime
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aind_dataverse_service_async_client.models import HistologyModel
from aind_labtracks_service_async_client.models import Task as LabTracksTask
from aind_sharepoint_service_async_client.models import (
    NSB2019List,
    NSB2023List,
)
from aind_tars_service_async_client import (
    Alias,
    PrepLotData,
    ViralPrep,
    VirusData,
)
from fastapi.testclient import TestClient

from tests.conftest import suppress_pydantic_serialization_warnings

TEST_DIR = Path(__file__).parent / ".."
EXAMPLE_NSB2019_JSON = (
    TEST_DIR / "resources" / "nsb2019" / "raw" / "list_item1.json"
)
EXAMPLE_NSB2023_JSON = (
    TEST_DIR / "resources" / "nsb2023" / "raw" / "list_item2.json"
)
EXAMPLE_HISTOLOGY_JSON = (
    TEST_DIR / "resources" / "dataverse" / "histology_response.json"
)


class TestRoute:
    """Test responses."""

    @patch("aind_labtracks_service_async_client.DefaultApi.get_tasks")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb2019")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb2023")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb_present")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_las2020")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_perfusions")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_protocols")
    @patch("aind_tars_service_async_client.DefaultApi.get_viral_prep_lots")
    @patch("aind_tars_service_async_client.DefaultApi.get_viruses")
    @patch(
        "aind_dataverse_service_async_client.DefaultApi.get_water_restriction"
    )
    @patch("aind_dataverse_service_async_client.DefaultApi.get_histology")
    def test_get_procedures_success(
        self,
        mock_get_histology: AsyncMock,
        mock_get_water_restriction: AsyncMock,
        mock_get_viruses: AsyncMock,
        mock_get_viral_prep_lots: AsyncMock,
        mock_get_protocols: AsyncMock,
        mock_get_perfusions: AsyncMock,
        mock_las: AsyncMock,
        mock_nsb_present: AsyncMock,
        mock_nsb2023: AsyncMock,
        mock_nsb2019: AsyncMock,
        mock_labtracks: AsyncMock,
        client: TestClient,
    ):
        """Tests successful retrieval of procedures."""
        mock_labtracks.return_value = [
            LabTracksTask(
                id="00000",
                type_name="Perfusion Gel",
                date_start=datetime(2022, 10, 11, 0, 0),
                date_end=datetime(2022, 10, 11, 4, 30),
                investigator_id="28803",
                task_object="000000",
                protocol_number="2002",
                task_status="F",
            )
        ]
        with open(EXAMPLE_NSB2019_JSON) as f:
            contents_nsb2019 = json.load(f)
        with open(EXAMPLE_NSB2023_JSON) as f:
            contents_nsb2023 = json.load(f)
        mock_nsb2019.return_value = [
            NSB2019List.model_validate(contents_nsb2019)
        ]
        mock_nsb2023.return_value = [
            NSB2023List.model_validate(contents_nsb2023)
        ]
        mock_nsb_present.return_value = []
        mock_las.return_value = []
        mock_get_perfusions.return_value = []
        mock_get_protocols.return_value = []
        mock_get_viral_prep_lots.return_value = [
            PrepLotData(
                lot="230929-12",
                viral_prep=ViralPrep(
                    virus=VirusData(
                        aliases=[Alias(is_preferred=True, name="v_123")]
                    )
                ),
            )
        ]
        mock_get_viruses.return_value = []
        mock_get_water_restriction.return_value = []
        with open(EXAMPLE_HISTOLOGY_JSON) as f:
            contents_histology = json.load(f)
        mock_get_histology.return_value = [
            HistologyModel.model_validate(r) for r in contents_histology
        ]

        with suppress_pydantic_serialization_warnings():
            response = client.get("/procedures/000000")
        assert response.status_code == 406
        mock_get_histology.assert_awaited_once_with(
            subject_id="000000", _request_timeout=30
        )
        assert (
            "Procedures" in response.json()["message"]
            or "procedures" in response.json()
        )

    @patch(
        "aind_metadata_service_server.mappers.procedures.ProceduresMapper"
        ".get_virus_strains"
    )
    @patch("aind_labtracks_service_async_client.DefaultApi.get_tasks")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb2019")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb2023")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb_present")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_las2020")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_perfusions")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_protocols")
    @patch("aind_tars_service_async_client.DefaultApi.get_viral_prep_lots")
    @patch("aind_tars_service_async_client.DefaultApi.get_viruses")
    @patch(
        "aind_dataverse_service_async_client.DefaultApi.get_water_restriction"
    )
    @patch("aind_dataverse_service_async_client.DefaultApi.get_histology")
    def test_get_procedures_looks_up_each_lot_and_virus_once(
        self,
        mock_get_histology: AsyncMock,
        mock_get_water_restriction: AsyncMock,
        mock_get_viruses: AsyncMock,
        mock_get_viral_prep_lots: AsyncMock,
        mock_get_protocols: AsyncMock,
        mock_get_perfusions: AsyncMock,
        mock_las: AsyncMock,
        mock_nsb_present: AsyncMock,
        mock_nsb2023: AsyncMock,
        mock_nsb2019: AsyncMock,
        mock_labtracks: AsyncMock,
        mock_get_virus_strains: MagicMock,
        client: TestClient,
    ):
        """Tests a lot used by two injections, and a virus shared by two
        prep lots, are each looked up in TARS only once."""
        mock_labtracks.return_value = []
        with open(EXAMPLE_NSB2023_JSON) as f:
            contents_nsb2023 = json.load(f)
        mock_nsb2019.return_value = []
        mock_nsb2023.return_value = [
            NSB2023List.model_validate(contents_nsb2023)
        ]
        mock_nsb_present.return_value = []
        mock_las.return_value = []
        mock_get_perfusions.return_value = []
        mock_get_protocols.return_value = []
        mock_get_virus_strains.return_value = ["230929-12", "230929-12"]
        prep_lot = PrepLotData(
            lot="230929-12",
            viral_prep=ViralPrep(
                virus=VirusData(
                    aliases=[Alias(is_preferred=True, name="v_123")]
                )
            ),
        )
        mock_get_viral_prep_lots.return_value = [prep_lot, prep_lot]
        mock_get_viruses.return_value = []
        mock_get_water_restriction.return_value = []
        mock_get_histology.return_value = []

        client.get("/procedures/000000")
        mock_get_viral_prep_lots.assert_awaited_once_with(
            lot="230929-12", _request_timeout=10
        )
        mock_get_viruses.assert_awaited_once_with(
            name="v_123", _request_timeout=10
        )

    @patch("aind_labtracks_service_async_client.DefaultApi.get_tasks")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb2019")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb2023")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb_present")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_las2020")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_perfusions")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_protocols")
    @patch("aind_tars_service_async_client.DefaultApi.get_viral_prep_lots")
    @patch("aind_tars_service_async_client.DefaultApi.get_viruses")
    @patch(
        "aind_dataverse_service_async_client.DefaultApi.get_water_restriction"
    )
    @patch("aind_dataverse_service_async_client.DefaultApi.get_histology")
    def test_get_procedures_fetches_protocols_and_tars_concurrently(
        self,
        mock_get_histology: AsyncMock,
        mock_get_water_restriction: AsyncMock,
        mock_get_viruses: AsyncMock,
        mock_get_viral_prep_lots: AsyncMock,
        mock_get_protocols: AsyncMock,
        mock_get_perfusions: AsyncMock,
        mock_las: AsyncMock,
        mock_nsb_present: AsyncMock,
        mock_nsb2023: AsyncMock,
        mock_nsb2019: AsyncMock,
        mock_labtracks: AsyncMock,
        client: TestClient,
    ):
        """Tests protocols lookups do not wait for TARS lookups to finish.

        The protocols mock only returns once the TARS mock has been called,
        so this times out if the two stages run one after the other.
        """
        tars_started = asyncio.Event()

        async def get_protocols(*args, **kwargs):
            """Wait for the TARS stage to start."""
            await asyncio.wait_for(tars_started.wait(), timeout=2)
            return []

        mock_labtracks.return_value = [
            LabTracksTask(
                id="00000",
                type_name="Perfusion Gel",
                date_start=datetime(2022, 10, 11, 0, 0),
                date_end=datetime(2022, 10, 11, 4, 30),
                investigator_id="28803",
                task_object="000000",
                protocol_number="2002",
                task_status="F",
            )
        ]
        with open(EXAMPLE_NSB2019_JSON) as f:
            contents_nsb2019 = json.load(f)
        with open(EXAMPLE_NSB2023_JSON) as f:
            contents_nsb2023 = json.load(f)
        mock_nsb2019.return_value = [
            NSB2019List.model_validate(contents_nsb2019)
        ]
        mock_nsb2023.return_value = [
            NSB2023List.model_validate(contents_nsb2023)
        ]
        mock_nsb_present.return_value = []
        mock_las.return_value = []
        mock_get_perfusions.return_value = []
        prep_lots = [
            PrepLotData(
                lot="230929-12",
                viral_prep=ViralPrep(
                    virus=VirusData(
                        aliases=[Alias(is_preferred=True, name="v_123")]
                    )
                ),
            )
        ]

        async def get_viral_prep_lots(*args, **kwargs):
            """Signal that the TARS stage has started."""
            tars_started.set()
            return prep_lots

        mock_get_protocols.side_effect = get_protocols
        mock_get_viral_prep_lots.side_effect = get_viral_prep_lots
        mock_get_viruses.return_value = []
        mock_get_water_restriction.return_value = []
        with open(EXAMPLE_HISTOLOGY_JSON) as f:
            contents_histology = json.load(f)
        mock_get_histology.return_value = [
            HistologyModel.model_validate(r) for r in contents_histology
        ]

        with suppress_pydantic_serialization_warnings():
            response = client.get("/procedures/000000")
        assert response.status_code == 406
        assert mock_get_protocols.await_count > 0
        assert mock_get_viral_prep_lots.await_count > 0

    @patch("aind_labtracks_service_async_client.DefaultApi.get_tasks")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb2019")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb2023")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb_present")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_las2020")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_perfusions")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_protocols")
    @patch("aind_tars_service_async_client.DefaultApi.get_viral_prep_lots")
    @patch("aind_tars_service_async_client.DefaultApi.get_viruses")
    @patch(
        "aind_dataverse_service_async_client.DefaultApi.get_water_restriction"
    )
    @patch("aind_dataverse_service_async_client.DefaultApi.get_histology")
    def test_get_procedures_no_data(
        self,
        mock_get_histology: AsyncMock,
        mock_get_water_restriction: AsyncMock,
        mock_get_viruses: AsyncMock,
        mock_get_viral_prep_lots: AsyncMock,
        mock_get_protocols: AsyncMock,
        mock_get_perfusions: AsyncMock,
        mock_las: AsyncMock,
        mock_nsb_present: AsyncMock,
        mock_nsb2023: AsyncMock,
        mock_nsb2019: AsyncMock,
        mock_labtracks: AsyncMock,
        client: TestClient,
    ):
        """Tests no data found"""
        mock_labtracks.return_value = []
        mock_nsb2019.return_value = []
        mock_nsb2023.return_value = []
        mock_nsb_present.return_value = []
        mock_las.return_value = []
        mock_get_perfusions.return_value = []
        mock_get_protocols.return_value = []
        mock_get_viral_prep_lots.return_value = []
        mock_get_viruses.return_value = []
        mock_get_water_restriction.return_value = []
        mock_get_histology.return_value = []

        response = client.get("/procedures/nonexistent_subject")
        assert response.status_code == 404
        assert "No Data Found" in response.json()["message"]

    @patch("aind_labtracks_service_async_client.DefaultApi.get_tasks")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb2019")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb2023")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb_present")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_las2020")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_perfusions")
    @patch(
        "aind_dataverse_service_async_client.DefaultApi.get_water_restriction"
    )
    @patch("aind_dataverse_service_async_client.DefaultApi.get_histology")
    def test_get_procedures_non_integer_subject_skips_labtracks(
        self,
        mock_get_histology: AsyncMock,
        mock_get_water_restriction: AsyncMock,
        mock_get_perfusions: AsyncMock,
        mock_las: AsyncMock,
        mock_nsb_present: AsyncMock,
        mock_nsb2023: AsyncMock,
        mock_nsb2019: AsyncMock,
        mock_labtracks: AsyncMock,
        client: TestClient,
    ):
        """Tests labtracks get_tasks is not called for non-integer ids"""
        mock_nsb2019.return_value = []
        mock_nsb2023.return_value = []
        mock_nsb_present.return_value = []
        mock_las.return_value = []
        mock_get_perfusions.return_value = []
        mock_get_water_restriction.return_value = []
        mock_get_histology.return_value = []

        response = client.get("/procedures/abc_123")
        assert response.status_code == 404
        mock_labtracks.assert_not_called()
        mock_nsb2019.assert_called_once()


if __name__ == "__main__":
    pytest.main([__file__])
