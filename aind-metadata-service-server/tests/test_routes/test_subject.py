"""Test subject routes"""

from datetime import datetime
from unittest.mock import AsyncMock, patch

import pytest
from aind_labtracks_service_async_client import MouseCustomClass
from aind_labtracks_service_async_client.models.subject import (
    Subject as LabtrackSubject,
)
from fastapi.testclient import TestClient


class TestRoute:
    """Test responses."""

    @patch("aind_mgi_service_async_client.DefaultApi.get_allele_info")
    @patch("aind_labtracks_service_async_client.DefaultApi.get_subject")
    def test_get_subject(
        self,
        mock_lb_api_get: AsyncMock,
        mock_mg_api_get: AsyncMock,
        client: TestClient,
    ):
        """Tests a good response"""
        mock_lb_api_get.return_value = [
            LabtrackSubject(
                id="632269",
                class_values=MouseCustomClass(
                    reserved_by="Person A",
                    reserved_date="2022-07-14T00:00:00-07:00",
                    reason=None,
                    solution="1xPBS",
                    full_genotype=(
                        "Pvalb-IRES-Cre/wt;RCL-somBiPoles_mCerulean-WPRE/wt"
                    ),
                    phenotype=(
                        "P19: TSTW. Small body, large head, slightly "
                        "dehydrated. 3.78g. P22: 5.59g. P26: 8.18g. "
                        "Normal body proportions. "
                    ),
                ),
                sex="F",
                birth_date=datetime(2022, 5, 1, 0, 0),
                species_name="mouse",
                cage_id="-99999999999999",
                room_id="-99999999999999.0000000000",
                paternal_id="623236",
                paternal_class_values=MouseCustomClass(
                    reserved_by="Person One ",
                    reserved_date="2022-11-01T00:00:00",
                    reason="eu-retire",
                    solution=None,
                    full_genotype="RCL-somBiPoles_mCerulean-WPRE/wt",
                    phenotype="P87: F.G. P133: Barberer. ",
                ),
                maternal_id="615310",
                maternal_class_values=MouseCustomClass(
                    reserved_by="Person One ",
                    reserved_date="2022-08-03T00:00:00",
                    reason="Eu-retire",
                    solution=None,
                    full_genotype="Pvalb-IRES-Cre/wt",
                    phenotype="P100: F.G.",
                ),
                group_name="Exp-ND-01-001-2109",
                group_description="BALB/c",
            )
        ]
        mock_mg_api_get.return_value = []
        response = client.get("api/v2/subject/632269")
        assert 200 == response.status_code
        assert 1 == len(mock_lb_api_get.mock_calls)
        assert 0 == len(mock_mg_api_get.mock_calls)  # 2

    @patch("aind_labtracks_service_async_client.DefaultApi.get_subject")
    def test_get_missing_subject(
        self,
        mock_lb_api_get: AsyncMock,
        client: TestClient,
    ):
        """Tests a missing data response"""

        mock_lb_api_get.return_value = []
        response = client.get("api/v2/subject/0")
        expected_response = {"detail": "Not found"}
        assert 404 == response.status_code
        assert expected_response == response.json()

    @patch("aind_mgi_service_async_client.DefaultApi.get_allele_info")
    @patch("aind_labtracks_service_async_client.DefaultApi.get_subject")
    def test_get_subject_edge_case(
        self,
        mock_lb_api_get: AsyncMock,
        mock_mg_api_get: AsyncMock,
        client: TestClient,
        caplog: pytest.LogCaptureFixture,
    ):
        """
        Tests a 409 with every subject when LabTracks returns more than one
        record for a subject ID."""
        mock_lb_api_get.return_value = [
            LabtrackSubject.model_construct(
                id="632269",
            ),
            LabtrackSubject.model_construct(
                id="632269",
            ),
        ]
        mock_mg_api_get.return_value = []
        response = client.get("api/v2/subject/632269")
        assert 409 == response.status_code
        assert 2 == len(response.json())
        assert (
            "Multiple LabTracks records found for subject_id"
            == response.headers["x-error-message"]
        )
        assert "Too many responses for 632269!" in caplog.text

    def test_get_subject_invalid_id(
        self,
        client: TestClient,
    ):
        """Tests handling of invalid subject ID"""
        response = client.get("api/v2/subject/abcd")
        expected_response = {
            "detail": (
                "Subject ID abcd is not valid."
                " Please specify a numeric subject ID."
            )
        }
        assert 406 == response.status_code
        assert expected_response == response.json()

    @patch("aind_labtracks_service_async_client.DefaultApi.get_subject")
    def test_get_labtracks_subject(
        self,
        mock_lb_api_get: AsyncMock,
        client: TestClient,
    ):
        """Tests good response labtracks subject"""
        mock_lb_api_get.return_value = [
            LabtrackSubject(
                id="632269",
                class_values=MouseCustomClass(
                    reserved_by="Person A",
                    reserved_date="2022-07-14T00:00:00-07:00",
                    reason=None,
                    solution="1xPBS",
                    full_genotype=(
                        "Pvalb-IRES-Cre/wt;RCL-somBiPoles_mCerulean-WPRE/wt"
                    ),
                    phenotype=(
                        "P19: TSTW. Small body, large head, slightly "
                        "dehydrated. 3.78g. P22: 5.59g. P26: 8.18g. "
                        "Normal body proportions. "
                    ),
                ),
                sex="F",
                birth_date=datetime(2022, 5, 1, 0, 0),
                species_name="mouse",
                cage_id="-99999999999999",
                room_id="-99999999999999.0000000000",
                paternal_id="623236",
                paternal_class_values=MouseCustomClass(
                    reserved_by="Person One ",
                    reserved_date="2022-11-01T00:00:00",
                    reason="eu-retire",
                    solution=None,
                    full_genotype="RCL-somBiPoles_mCerulean-WPRE/wt",
                    phenotype="P87: F.G. P133: Barberer. ",
                ),
                maternal_id="615310",
                maternal_class_values=MouseCustomClass(
                    reserved_by="Person One ",
                    reserved_date="2022-08-03T00:00:00",
                    reason="Eu-retire",
                    solution=None,
                    full_genotype="Pvalb-IRES-Cre/wt",
                    phenotype="P100: F.G.",
                ),
                group_name="Exp-ND-01-001-2109",
                group_description="BALB/c",
            )
        ]
        response = client.get("api/v2/labtracks/subject?subject_id=632269")
        assert 200 == response.status_code

    @patch("aind_labtracks_service_async_client.DefaultApi.get_subject")
    def test_get_missing_labtracks_subject(
        self,
        mock_lb_api_get: AsyncMock,
        client: TestClient,
    ):
        """Tests handling of LabTracks API errors"""
        mock_lb_api_get.return_value = []
        response = client.get("api/v2/labtracks/subject?subject_id=632269")
        assert 404 == response.status_code

    def test_get_labtracks_subject_invalid_id(
        self,
        client: TestClient,
    ):
        """Tests handling of invalid subject ID for LabTracks"""
        response = client.get("api/v2/labtracks/subject?subject_id=abcd")
        expected_response = {
            "detail": (
                "Subject ID abcd is not valid."
                " Please specify a numeric subject ID."
            )
        }
        assert 406 == response.status_code
        assert expected_response == response.json()

    @patch(
        "aind_labtracks_service_async_client.DefaultApi."
        "get_subject_by_protocol_number"
    )
    def test_get_labtracks_subject_by_protocol_number(
        self,
        mock_lb_api_get: AsyncMock,
        client: TestClient,
    ):
        """Tests good response labtracks subject"""
        mock_lb_api_get.return_value = [
            LabtrackSubject(
                id="632269",
                class_values=MouseCustomClass(
                    reserved_by="Person A",
                    reserved_date="2022-07-14T00:00:00-07:00",
                    reason=None,
                    solution="1xPBS",
                    full_genotype=(
                        "Pvalb-IRES-Cre/wt;RCL-somBiPoles_mCerulean-WPRE/wt"
                    ),
                    phenotype=(
                        "P19: TSTW. Small body, large head, slightly "
                        "dehydrated. 3.78g. P22: 5.59g. P26: 8.18g. "
                        "Normal body proportions. "
                    ),
                ),
                sex="F",
                birth_date=datetime(2022, 5, 1, 0, 0),
                species_name="mouse",
                cage_id="-99999999999999",
                room_id="-99999999999999.0000000000",
                paternal_id="623236",
                paternal_class_values=MouseCustomClass(
                    reserved_by="Person One ",
                    reserved_date="2022-11-01T00:00:00",
                    reason="eu-retire",
                    solution=None,
                    full_genotype="RCL-somBiPoles_mCerulean-WPRE/wt",
                    phenotype="P87: F.G. P133: Barberer. ",
                ),
                protocol_number="0401",
                maternal_id="615310",
                maternal_class_values=MouseCustomClass(
                    reserved_by="Person One ",
                    reserved_date="2022-08-03T00:00:00",
                    reason="Eu-retire",
                    solution=None,
                    full_genotype="Pvalb-IRES-Cre/wt",
                    phenotype="P100: F.G.",
                ),
                group_name="Exp-ND-01-001-2109",
                group_description="BALB/c",
            )
        ]
        response = client.get(
            "api/v2/labtracks/subject_by_protocol_number?protocol_number=0401"
        )
        assert 200 == response.status_code


if __name__ == "__main__":
    pytest.main([__file__])
