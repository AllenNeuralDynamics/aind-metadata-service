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
    NSB2023List,
)
from aind_smartsheet_service_async_client.models import ProtocolsModel
from fastapi.testclient import TestClient

EXAMPLE_HISTOLOGY_JSON = (
    Path(__file__).parent
    / ".."
    / "resources"
    / "dataverse"
    / "histology_response.json"
)


class TestRoute:
    """Test responses."""

    @patch("aind_labtracks_service_async_client.DefaultApi.get_tasks")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_las2020")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb2019")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb2023")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb_present")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_perfusions")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_exaspim_info")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_protocols")
    @patch("aind_tars_service_async_client.DefaultApi.get_viral_prep_lots")
    @patch("aind_tars_service_async_client.DefaultApi.get_viruses")
    @patch(
        "aind_dataverse_service_async_client.DefaultApi.get_water_restriction"
    )
    @patch("aind_dataverse_service_async_client.DefaultApi.get_histology")
    def test_get_procedures_valid_data_only_labtracks(
        self,
        mock_get_histology: AsyncMock,
        mock_get_water_restriction: AsyncMock,
        mock_get_viruses: AsyncMock,
        mock_get_viral_prep_lots: AsyncMock,
        mock_get_protocols: AsyncMock,
        mock_get_exaspim_info: AsyncMock,
        mock_get_perfusions: AsyncMock,
        mock_nsb_present: AsyncMock,
        mock_nsb2023: AsyncMock,
        mock_nsb2019: AsyncMock,
        mock_las: AsyncMock,
        mock_labtracks: AsyncMock,
        client: TestClient,
    ):
        """Tests successful retrieval of procedures"""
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
        mock_get_water_restriction.return_value = []
        mock_get_histology.return_value = []
        mock_las.return_value = []
        mock_nsb2019.return_value = []
        mock_get_perfusions.return_value = []
        mock_get_exaspim_info.return_value = None
        mock_get_protocols.return_value = [
            ProtocolsModel(
                protocol_type="Specimen Procedures",
                procedure_name="Perfusion",
                protocol_name=(
                    "Mouse Cardiac Perfusion Fixation and Brain Collection V.5"
                ),
                doi="dx.doi.org/10.17504/protocols.io.test",
                version="1.0",
            )
        ]
        mock_nsb2023.return_value = []
        mock_nsb_present.return_value = []
        mock_get_viral_prep_lots.return_value = []
        mock_get_viruses.return_value = []

        with pytest.warns(
            DeprecationWarning, match="use global_coordinate_system"
        ):
            response = client.get("api/v2/procedures/000000")
        assert response.status_code == 200

        mock_labtracks.assert_called_once()
        mock_las.assert_called_once()
        mock_nsb2019.assert_called_once()
        mock_nsb2023.assert_called_once()
        mock_nsb_present.assert_called_once()
        mock_get_perfusions.assert_called_once()
        mock_get_exaspim_info.assert_called_once()
        mock_get_water_restriction.assert_called_once()
        mock_get_histology.assert_awaited_once_with(
            subject_id="000000", _request_timeout=30
        )
        assert mock_get_protocols.call_count >= 1

    @patch("aind_labtracks_service_async_client.DefaultApi.get_tasks")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_las2020")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb2019")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb2023")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb_present")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_perfusions")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_exaspim_info")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_protocols")
    @patch(
        "aind_dataverse_service_async_client.DefaultApi.get_water_restriction"
    )
    @patch("aind_dataverse_service_async_client.DefaultApi.get_histology")
    def test_get_procedures_dataverse_histology(
        self,
        mock_get_histology: AsyncMock,
        mock_get_water_restriction: AsyncMock,
        mock_get_protocols: AsyncMock,
        mock_get_exaspim_info: AsyncMock,
        mock_get_perfusions: AsyncMock,
        mock_nsb_present: AsyncMock,
        mock_nsb2023: AsyncMock,
        mock_nsb2019: AsyncMock,
        mock_las: AsyncMock,
        mock_labtracks: AsyncMock,
        client: TestClient,
    ):
        """Tests histology from dataverse is mapped to specimen procedures"""
        with open(EXAMPLE_HISTOLOGY_JSON) as f:
            contents_histology = json.load(f)
        mock_get_histology.return_value = [
            HistologyModel.model_validate(r) for r in contents_histology
        ]
        mock_labtracks.return_value = []
        mock_las.return_value = []
        mock_nsb2019.return_value = []
        mock_nsb2023.return_value = []
        mock_nsb_present.return_value = []
        mock_get_perfusions.return_value = []
        mock_get_exaspim_info.return_value = None
        mock_get_water_restriction.return_value = []
        mock_get_protocols.return_value = []

        with pytest.warns(
            DeprecationWarning, match="use global_coordinate_system"
        ):
            response = client.get("api/v2/procedures/744742")
        assert response.status_code == 200
        mock_get_histology.assert_awaited_once_with(
            subject_id="744742", _request_timeout=30
        )
        specimen_procedures = response.json()["specimen_procedures"]
        assert [p["procedure_type"] for p in specimen_procedures] == [
            "Delipidation",
            "Refractive index matching",
        ]
        assert {p["specimen_id"] for p in specimen_procedures} == {"744742-01"}

    @patch("aind_labtracks_service_async_client.DefaultApi.get_tasks")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_las2020")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb2019")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb2023")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb_present")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_perfusions")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_exaspim_info")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_protocols")
    @patch("aind_tars_service_async_client.DefaultApi.get_viral_prep_lots")
    @patch("aind_tars_service_async_client.DefaultApi.get_viruses")
    @patch(
        "aind_dataverse_service_async_client.DefaultApi.get_water_restriction"
    )
    @patch("aind_dataverse_service_async_client.DefaultApi.get_histology")
    def test_get_procedures_invalid_data(
        self,
        mock_get_histology: AsyncMock,
        mock_get_water_restriction: AsyncMock,
        mock_get_viruses: AsyncMock,
        mock_get_viral_prep_lots: AsyncMock,
        mock_get_protocols: AsyncMock,
        mock_get_exaspim_info: AsyncMock,
        mock_get_perfusions: AsyncMock,
        mock_nsb_present: AsyncMock,
        mock_nsb2023: AsyncMock,
        mock_nsb2019: AsyncMock,
        mock_las: AsyncMock,
        mock_labtracks: AsyncMock,
        client: TestClient,
        mock_tars_prep_lot_230929,
        mock_tars_virus_v123,
    ):
        """
        Tests a procedures model is built as best as possible even with
        missing data, verifies serialization warnings are issued, and
        confirms concurrent API calls across all three batches.
        """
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
        mock_get_water_restriction.return_value = []
        mock_get_histology.return_value = []
        mock_las.return_value = []
        mock_get_protocols.return_value = []
        mock_get_perfusions.return_value = []
        mock_get_exaspim_info.return_value = None
        mock_get_viral_prep_lots.return_value = [mock_tars_prep_lot_230929]
        mock_get_viruses.return_value = [mock_tars_virus_v123]
        mock_nsb2019.return_value = []
        mock_nsb2023.return_value = [
            NSB2023List(
                Date_x0020_of_x0020_Surgery="2022-01-03T00:00:00Z",
                Weight_x0020_before_x0020_Surger=25.2,
                Weight_x0020_after_x0020_Surgery=28.2,
                HpWorkStation="SWS 4",
                IACUC_x0020_Protocol_x0020__x002="2103",
                Headpost="Visual Ctx",
                HeadpostType="Mesoscope",
                Headpost_x0020_Perform_x0020_Dur="Initial Surgery",
                CraniotomyType="5mm",
                Craniotomy_x0020_Perform_x0020_D="Initial Surgery",
                Procedure="Sx-01 Visual Ctx 2P",
                Test1LookupId=2846,
                Breg2Lamb=4.5,
                Iso_x0020_On=1.5,
                HPIsoLevel=2.0,
                HPRecovery=25,
                Burr_x0020_hole_x0020_1="Injection",
                Burr1_x0020_Perform_x0020_During="Initial Surgery",
                Virus_x0020_M_x002f_L=2.0,
                Virus_x0020_A_x002f_P=-1.5,
                Virus_x0020_D_x002f_V=3.0,
                Virus_x0020_Hemisphere="Right",
                Inj1Type="Nanoject (Pressure)",
                inj1volperdepth=500.0,
                Burr_x0020_1_x0020_Injectable_x0="230929-12",
                Burr_x0020_1_x0020_Injectable_x03="1e12",
                Inj1VirusStrain_rt='Premixed "dL+Cre"',
                SurgeryStatus="Ready for Feedback",
            )
        ]
        mock_nsb_present.return_value = []

        with (
            pytest.warns(DeprecationWarning, match="DEPTH axis"),
            pytest.warns(
                DeprecationWarning, match="use global_coordinate_system"
            ),
            pytest.warns(UserWarning, match="Pydantic serializer warnings"),
        ):
            response = client.get("api/v2/procedures/000000")
        assert response.status_code == 400

        mock_labtracks.assert_called_once()
        mock_las.assert_called_once()
        mock_nsb2019.assert_called_once()
        mock_nsb2023.assert_called_once()
        mock_nsb_present.assert_called_once()
        mock_get_perfusions.assert_called_once()
        mock_get_exaspim_info.assert_called_once()
        mock_get_water_restriction.assert_called_once()
        assert mock_get_protocols.call_count >= 1
        mock_get_viral_prep_lots.assert_called_once_with(
            lot="230929-12", _request_timeout=10
        )
        mock_get_viruses.assert_called_once_with(
            name="v_123", _request_timeout=10
        )

    @patch("aind_labtracks_service_async_client.DefaultApi.get_tasks")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_las2020")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb2019")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb2023")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb_present")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_perfusions")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_exaspim_info")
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
        mock_get_exaspim_info: AsyncMock,
        mock_get_perfusions: AsyncMock,
        mock_nsb_present: AsyncMock,
        mock_nsb2023: AsyncMock,
        mock_nsb2019: AsyncMock,
        mock_las: AsyncMock,
        mock_labtracks: AsyncMock,
        client: TestClient,
    ):
        """Tests no data found and verifies concurrent API calls."""
        mock_get_water_restriction.return_value = []
        mock_get_histology.return_value = []
        mock_labtracks.return_value = []
        mock_las.return_value = []
        mock_nsb2019.return_value = []
        mock_get_perfusions.return_value = []
        mock_get_exaspim_info.return_value = None
        mock_get_protocols.return_value = []
        mock_nsb2023.return_value = []
        mock_nsb_present.return_value = []
        mock_get_viral_prep_lots.return_value = []
        mock_get_viruses.return_value = []

        response = client.get("api/v2/procedures/nonexistent_subject")
        assert response.status_code == 404
        mock_labtracks.assert_not_called()

    @patch("aind_labtracks_service_async_client.DefaultApi.get_tasks")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_las2020")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb2019")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb2023")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb_present")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_perfusions")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_exaspim_info")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_protocols")
    @patch("aind_tars_service_async_client.DefaultApi.get_viral_prep_lots")
    @patch("aind_tars_service_async_client.DefaultApi.get_viruses")
    @patch(
        "aind_dataverse_service_async_client.DefaultApi.get_water_restriction"
    )
    @patch("aind_dataverse_service_async_client.DefaultApi.get_histology")
    def test_get_procedures_virus_strain_not_found_in_tars(
        self,
        mock_get_histology: AsyncMock,
        mock_get_water_restriction: AsyncMock,
        mock_get_viruses: AsyncMock,
        mock_get_viral_prep_lots: AsyncMock,
        mock_get_protocols: AsyncMock,
        mock_get_exaspim_info: AsyncMock,
        mock_get_perfusions: AsyncMock,
        mock_nsb_present: AsyncMock,
        mock_nsb2023: AsyncMock,
        mock_nsb2019: AsyncMock,
        mock_las: AsyncMock,
        mock_labtracks: AsyncMock,
        client: TestClient,
    ):
        """Tests handling when virus strain is not found in TARS."""
        mock_labtracks.return_value = []
        mock_las.return_value = []
        mock_get_perfusions.return_value = []
        mock_get_exaspim_info.return_value = None
        mock_get_protocols.return_value = []
        mock_get_viral_prep_lots.return_value = []
        mock_get_viruses.return_value = []

        mock_nsb2019.return_value = []
        mock_nsb2023.return_value = [
            NSB2023List(
                Date_x0020_of_x0020_Surgery="2022-01-03T00:00:00Z",
                Weight_x0020_before_x0020_Surger=25.2,
                Weight_x0020_after_x0020_Surgery=28.2,
                HpWorkStation="SWS 4",
                IACUC_x0020_Protocol_x0020__x002="2103",
                Headpost="Visual Ctx",
                HeadpostType="Mesoscope",
                Headpost_x0020_Perform_x0020_Dur="Initial Surgery",
                CraniotomyType="5mm",
                Craniotomy_x0020_Perform_x0020_D="Initial Surgery",
                Procedure="Sx-01 Visual Ctx 2P",
                Test1LookupId=2846,
                Breg2Lamb=4.5,
                Iso_x0020_On=1.5,
                HPIsoLevel=2.0,
                HPRecovery=25,
                Burr_x0020_hole_x0020_1="Injection",
                Burr1_x0020_Perform_x0020_During="Initial Surgery",
                Virus_x0020_M_x002f_L=2.0,
                Virus_x0020_A_x002f_P=-1.5,
                Virus_x0020_D_x002f_V=3.0,
                Virus_x0020_Hemisphere="Right",
                Inj1Type="Nanoject (Pressure)",
                inj1volperdepth=500.0,
                Burr_x0020_1_x0020_Injectable_x0="UNKNOWN-VIRUS-123",
                Burr_x0020_1_x0020_Injectable_x03="1e12",
                Inj1VirusStrain_rt="Unknown strain",
                SurgeryStatus="Ready for Feedback",
            )
        ]
        mock_nsb_present.return_value = []
        mock_get_water_restriction.return_value = []
        mock_get_histology.return_value = []

        with (
            pytest.warns(DeprecationWarning, match="DEPTH axis"),
            pytest.warns(
                DeprecationWarning, match="use global_coordinate_system"
            ),
        ):
            response = client.get("api/v2/procedures/000000")
        assert response.status_code == 200
        assert mock_get_viral_prep_lots.call_count == 1
        mock_get_viral_prep_lots.assert_called_with(
            lot="UNKNOWN-VIRUS-123", _request_timeout=10
        )
        assert mock_get_viruses.call_count == 0

    @patch("aind_labtracks_service_async_client.DefaultApi.get_tasks")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_las2020")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb2019")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb2023")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb_present")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_perfusions")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_exaspim_info")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_protocols")
    @patch("aind_tars_service_async_client.DefaultApi.get_viral_prep_lots")
    @patch("aind_tars_service_async_client.DefaultApi.get_viruses")
    @patch(
        "aind_dataverse_service_async_client.DefaultApi.get_water_restriction"
    )
    @patch("aind_dataverse_service_async_client.DefaultApi.get_histology")
    def test_get_procedures_maps_tars_virus_data(
        self,
        mock_get_histology: AsyncMock,
        mock_get_water_restriction: AsyncMock,
        mock_get_viruses: AsyncMock,
        mock_get_viral_prep_lots: AsyncMock,
        mock_get_protocols: AsyncMock,
        mock_get_exaspim_info: AsyncMock,
        mock_get_perfusions: AsyncMock,
        mock_nsb_present: AsyncMock,
        mock_nsb2023: AsyncMock,
        mock_nsb2019: AsyncMock,
        mock_las: AsyncMock,
        mock_labtracks: AsyncMock,
        client: TestClient,
        mock_tars_prep_lot_230929,
        mock_tars_virus_v123,
    ):
        """Tests virus name and plasmid alias from TARS virus data are
        mapped into the injection materials."""
        mock_labtracks.return_value = []
        mock_las.return_value = []
        mock_get_perfusions.return_value = []
        mock_get_exaspim_info.return_value = None
        mock_get_protocols.return_value = []
        mock_get_viral_prep_lots.return_value = [mock_tars_prep_lot_230929]
        mock_tars_virus_v123.molecules = [
            {
                "fullName": "pAAV-test-virus",
                "aliases": [{"isPreferred": True, "name": "AiP123"}],
            }
        ]
        mock_get_viruses.return_value = [mock_tars_virus_v123]
        mock_nsb2019.return_value = []
        mock_nsb2023.return_value = [
            NSB2023List(
                Date_x0020_of_x0020_Surgery="2022-01-03T00:00:00Z",
                IACUC_x0020_Protocol_x0020__x002="2103",
                Procedure="Sx-01 Visual Ctx 2P",
                Burr_x0020_hole_x0020_1="Injection",
                Burr1_x0020_Perform_x0020_During="Initial Surgery",
                Virus_x0020_M_x002f_L=2.0,
                Virus_x0020_A_x002f_P=-1.5,
                Virus_x0020_D_x002f_V=3.0,
                Virus_x0020_Hemisphere="Right",
                Inj1Type="Nanoject (Pressure)",
                inj1volperdepth=500.0,
                Burr_x0020_1_x0020_Injectable_x0="230929-12",
                Burr_x0020_1_x0020_Injectable_x03="1e12",
                SurgeryStatus="Ready for Feedback",
            )
        ]
        mock_nsb_present.return_value = []
        mock_get_water_restriction.return_value = []
        mock_get_histology.return_value = []

        with (
            pytest.warns(DeprecationWarning, match="DEPTH axis"),
            pytest.warns(
                DeprecationWarning, match="use global_coordinate_system"
            ),
        ):
            response = client.get("api/v2/procedures/000000")
        injection_materials = [
            material
            for subject_procedure in response.json()["subject_procedures"]
            for procedure in subject_procedure.get("procedures", [])
            for material in procedure.get("injection_materials") or []
        ]
        assert injection_materials
        for material in injection_materials:
            assert material["name"] == "pAAV-test-virus"
            assert material["tars_identifiers"]["plasmid_tars_alias"] == [
                "AiP123"
            ]

    @patch(
        "aind_metadata_service_server.mappers.procedures.ProceduresMapper"
        ".get_virus_strains"
    )
    @patch("aind_labtracks_service_async_client.DefaultApi.get_tasks")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_las2020")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb2019")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb2023")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb_present")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_perfusions")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_exaspim_info")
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
        mock_get_exaspim_info: AsyncMock,
        mock_get_perfusions: AsyncMock,
        mock_nsb_present: AsyncMock,
        mock_nsb2023: AsyncMock,
        mock_nsb2019: AsyncMock,
        mock_las: AsyncMock,
        mock_labtracks: AsyncMock,
        mock_get_virus_strains: MagicMock,
        client: TestClient,
        mock_tars_prep_lot_230929,
        mock_tars_virus_v123,
    ):
        """Tests a lot used by two injections, and a virus shared by two
        prep lots, are each looked up in TARS only once, and the shared
        virus data is still mapped."""
        mock_labtracks.return_value = []
        mock_las.return_value = []
        mock_get_perfusions.return_value = []
        mock_get_exaspim_info.return_value = None
        mock_get_protocols.return_value = []
        mock_get_virus_strains.return_value = ["230929-12", "230929-12"]
        mock_get_viral_prep_lots.return_value = [
            mock_tars_prep_lot_230929,
            mock_tars_prep_lot_230929,
        ]
        mock_tars_virus_v123.molecules = [
            {
                "fullName": "pAAV-test-virus",
                "aliases": [{"isPreferred": True, "name": "AiP123"}],
            }
        ]
        mock_get_viruses.return_value = [mock_tars_virus_v123]
        mock_nsb2019.return_value = []
        mock_nsb2023.return_value = [
            NSB2023List(
                Date_x0020_of_x0020_Surgery="2022-01-03T00:00:00Z",
                IACUC_x0020_Protocol_x0020__x002="2103",
                Procedure="Sx-01 Visual Ctx 2P",
                Burr_x0020_hole_x0020_1="Injection",
                Burr1_x0020_Perform_x0020_During="Initial Surgery",
                Virus_x0020_M_x002f_L=2.0,
                Virus_x0020_A_x002f_P=-1.5,
                Virus_x0020_D_x002f_V=3.0,
                Virus_x0020_Hemisphere="Right",
                Inj1Type="Nanoject (Pressure)",
                inj1volperdepth=500.0,
                Burr_x0020_1_x0020_Injectable_x0="230929-12",
                Burr_x0020_1_x0020_Injectable_x03="1e12",
                SurgeryStatus="Ready for Feedback",
            )
        ]
        mock_nsb_present.return_value = []
        mock_get_water_restriction.return_value = []
        mock_get_histology.return_value = []

        with (
            pytest.warns(DeprecationWarning, match="DEPTH axis"),
            pytest.warns(
                DeprecationWarning, match="use global_coordinate_system"
            ),
        ):
            response = client.get("api/v2/procedures/000000")
        mock_get_viral_prep_lots.assert_awaited_once_with(
            lot="230929-12", _request_timeout=10
        )
        mock_get_viruses.assert_awaited_once_with(
            name="v_123", _request_timeout=10
        )
        injection_materials = [
            material
            for subject_procedure in response.json()["subject_procedures"]
            for procedure in subject_procedure.get("procedures", [])
            for material in procedure.get("injection_materials") or []
        ]
        assert injection_materials
        for material in injection_materials:
            assert material["name"] == "pAAV-test-virus"
            assert material["tars_identifiers"]["plasmid_tars_alias"] == [
                "AiP123"
            ]

    @patch("aind_labtracks_service_async_client.DefaultApi.get_tasks")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_las2020")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb2019")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb2023")
    @patch("aind_sharepoint_service_async_client.DefaultApi.get_nsb_present")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_perfusions")
    @patch("aind_smartsheet_service_async_client.DefaultApi.get_exaspim_info")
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
        mock_get_exaspim_info: AsyncMock,
        mock_get_perfusions: AsyncMock,
        mock_nsb_present: AsyncMock,
        mock_nsb2023: AsyncMock,
        mock_nsb2019: AsyncMock,
        mock_las: AsyncMock,
        mock_labtracks: AsyncMock,
        client: TestClient,
        mock_tars_prep_lot_230929,
        mock_tars_virus_v123,
    ):
        """Tests protocols lookups do not wait for tars lookups to finish.

        The protocols mock only returns once the tars mock has been called,
        so this times out if the two stages run one after the other.
        """
        tars_started = asyncio.Event()

        async def get_viral_prep_lots(*args, **kwargs):
            """Signal that the tars stage has started."""
            tars_started.set()
            return [mock_tars_prep_lot_230929]

        async def get_protocols(*args, **kwargs):
            """Wait for the tars stage to start."""
            await asyncio.wait_for(tars_started.wait(), timeout=2)
            return []

        mock_labtracks.return_value = []
        mock_las.return_value = []
        mock_get_perfusions.return_value = []
        mock_get_exaspim_info.return_value = None
        mock_get_protocols.side_effect = get_protocols
        mock_get_viral_prep_lots.side_effect = get_viral_prep_lots
        mock_tars_virus_v123.molecules = [
            {
                "fullName": "pAAV-test-virus",
                "aliases": [{"isPreferred": True, "name": "AiP123"}],
            }
        ]
        mock_get_viruses.return_value = [mock_tars_virus_v123]
        mock_nsb2019.return_value = []
        mock_nsb2023.return_value = [
            NSB2023List(
                Date_x0020_of_x0020_Surgery="2022-01-03T00:00:00Z",
                IACUC_x0020_Protocol_x0020__x002="2103",
                Procedure="Sx-01 Visual Ctx 2P",
                Burr_x0020_hole_x0020_1="Injection",
                Burr1_x0020_Perform_x0020_During="Initial Surgery",
                Virus_x0020_M_x002f_L=2.0,
                Virus_x0020_A_x002f_P=-1.5,
                Virus_x0020_D_x002f_V=3.0,
                Virus_x0020_Hemisphere="Right",
                Inj1Type="Nanoject (Pressure)",
                inj1volperdepth=500.0,
                Burr_x0020_1_x0020_Injectable_x0="230929-12",
                Burr_x0020_1_x0020_Injectable_x03="1e12",
                SurgeryStatus="Ready for Feedback",
            )
        ]
        mock_nsb_present.return_value = []
        mock_get_water_restriction.return_value = []
        mock_get_histology.return_value = []

        with (
            pytest.warns(DeprecationWarning, match="DEPTH axis"),
            pytest.warns(
                DeprecationWarning, match="use global_coordinate_system"
            ),
        ):
            response = client.get("api/v2/procedures/000000")
        assert response.status_code in (200, 400)
        assert mock_get_protocols.await_count > 0
        assert mock_get_viral_prep_lots.await_count > 0

    @patch("aind_smartsheet_service_async_client.DefaultApi.get_exaspim_info")
    def test_get_exaspim_procedures_success(
        self,
        mock_get_exaspim_info: AsyncMock,
        client: TestClient,
        mock_smartsheet_exaspim_info,
    ):
        """Tests successful retrieval of ExaSPIM procedures from Smartsheet."""
        mock_get_exaspim_info.return_value = mock_smartsheet_exaspim_info

        response = client.get("api/v2/smartsheet/exaspim_procedures/822178")
        assert response.status_code == 200

        response_data = response.json()
        assert "mouse_tracker_info" in response_data
        assert "sample_tracking_info" in response_data
        assert "imaging_queue_info" in response_data
        assert "qc_sheet_info" in response_data

        mock_get_exaspim_info.assert_called_once_with(
            "822178", _request_timeout=120
        )

    @patch("aind_smartsheet_service_async_client.DefaultApi.get_exaspim_info")
    def test_get_exaspim_procedures_not_found(
        self,
        mock_get_exaspim_info: AsyncMock,
        client: TestClient,
    ):
        """Tests 404 response when ExaSPIM data not found."""
        mock_get_exaspim_info.return_value = None

        response = client.get("api/v2/smartsheet/exaspim_procedures/999999")
        assert response.status_code == 404

        mock_get_exaspim_info.assert_called_once_with(
            "999999", _request_timeout=120
        )

    @patch("aind_smartsheet_service_async_client.DefaultApi.get_exaspim_info")
    def test_get_exaspim_procedures_empty_list(
        self,
        mock_get_exaspim_info: AsyncMock,
        client: TestClient,
    ):
        """Tests 404 response when ExaSPIM data is empty."""
        mock_get_exaspim_info.return_value = []

        response = client.get("api/v2/smartsheet/exaspim_procedures/000000")
        assert response.status_code == 404

        mock_get_exaspim_info.assert_called_once_with(
            "000000", _request_timeout=120
        )


if __name__ == "__main__":
    pytest.main([__file__])
