"""Module to test ProceduresMapper class"""

import json
import unittest
from datetime import date, datetime
from pathlib import Path

from aind_data_schema.core.procedures import (
    Craniotomy,
    NanojectInjection,
    Perfusion,
    Procedures,
    ProtectiveMaterial,
    RetroOrbitalInjection,
    Surgery,
    TarsVirusIdentifiers,
    ViralMaterial,
    VirusPrepType,
)
from aind_dataverse_service_async_client.models import (
    HistologyModel,
    WaterRestrictionModel,
)
from aind_labtracks_service_async_client.models.task import (
    Task as LabTracksTask,
)
from aind_sharepoint_service_async_client.models.las2020_list import (
    Las2020List,
)
from aind_sharepoint_service_async_client.models.nsb2019_list import (
    NSB2019List,
)
from aind_sharepoint_service_async_client.models.nsb2023_list import (
    NSB2023List,
)
from aind_smartsheet_service_async_client.models import PerfusionsModel

from aind_metadata_service_server.mappers.procedures import (
    ProceduresMapper,
    ProtocolNames,
)
from aind_metadata_service_server.models import (
    ProtocolInformation,
    ViralMaterialInformation,
)

TEST_DIR = Path(__file__).parent / ".."
EXAMPLE_NSB2019_JSON = (
    TEST_DIR / "resources" / "nsb2019" / "raw" / "list_item1.json"
)
EXAMPLE_NSB2023_JSON = (
    TEST_DIR / "resources" / "nsb2023" / "raw" / "list_item1.json"
)
EXAMPLE_LAS2020_JSON = (
    TEST_DIR / "resources" / "las2020" / "raw" / "list_item1.json"
)
EXAMPLE_DATAVERSE_JSON = (
    TEST_DIR / "resources" / "dataverse" / "wr_response.json"
)
EXAMPLE_HISTOLOGY_JSON = (
    TEST_DIR / "resources" / "dataverse" / "histology_response.json"
)


class TestProcedures(unittest.TestCase):
    """Test procedures mapper functionality"""

    def setUp(self):
        """Set up test data before each test method"""
        self.labtracks_tasks = [
            LabTracksTask(
                id="0",
                type_name="Perfusion Gel",
                date_start=datetime(2022, 10, 11, 0, 0),
                date_end=datetime(2022, 10, 11, 4, 30),
                investigator_id="28803",
                task_object="115977",
                protocol_number="2002",
                task_status="F",
            ),
            LabTracksTask(
                id="0",
                type_name="Perfusion Gel",
                date_start=datetime(2022, 10, 11, 0, 0),
                date_end=datetime(2022, 10, 11, 4, 30),
                investigator_id="28803",
                task_object="115977",
                protocol_number="2002",
                task_status="C",
            ),
            LabTracksTask(
                id="10000",
                type_name="RO Injection VGT",
                date_start=datetime(2022, 5, 11, 0, 0),
                date_end=datetime(2022, 5, 12, 0, 0),
                investigator_id="28803",
                task_object="115977",
                protocol_number="2002",
                task_status="F",
            ),
        ]
        self.perfusions_sheet = [
            PerfusionsModel(
                subject_id="115977.0",
                var_date=date(2023, 10, 2),
                experimenter="Person S",
                iacuc_protocol=(
                    "2109 - Analysis of brain - wide neural circuits in the"
                    " mouse"
                ),
                animal_weight_prior="22.0",
                output_specimen_id="115977.0",
                postfix_solution="1xPBS",
                notes="Good",
            )
        ]
        with open(EXAMPLE_NSB2019_JSON) as f:
            nsb2019_contents = json.load(f)
        self.nsb_2019 = [NSB2019List.model_validate(nsb2019_contents)]
        with open(EXAMPLE_NSB2023_JSON) as f:
            nsb2023_contents = json.load(f)
        self.nsb_2023 = [NSB2023List.model_validate(nsb2023_contents)]
        with open(EXAMPLE_LAS2020_JSON) as f:
            las2020_contents = json.load(f)
        self.las2020 = [Las2020List.model_validate(las2020_contents)]
        with open(EXAMPLE_DATAVERSE_JSON, "r") as f:
            wr_raw = json.load(f)
        self.dataverse_water_restriction = [
            WaterRestrictionModel.model_validate(r) for r in wr_raw
        ]
        with open(EXAMPLE_HISTOLOGY_JSON, "r") as f:
            histology_raw = json.load(f)
        self.dataverse_histology = [
            HistologyModel.model_validate(r) for r in histology_raw
        ]

    def test_map_dataverse_to_aind_water_restrictions(self):
        """Tests _map_dataverse_to_aind_water_restrictions method."""
        mapper = ProceduresMapper(
            dataverse_water_restriction=self.dataverse_water_restriction
        )
        water_restriction = mapper._map_dataverse_to_aind_water_restrictions()
        self.assertEqual(1, len(water_restriction))

    def test_map_dataverse_to_aind_water_restrictions_edge_cases(self):
        """Tests _map_dataverse_to_aind_water_restrictions edge cases."""

        # Assume we get a list of responses like stop, start, start.
        # We usually expect start, stop, start, stop, etc.
        edge_case_response = [
            {
                "mouse_id": "1",
                "change_date_time": "2026-08-11T23:32:30Z",
                "new_value": "adlib: paused water restriction",
                "old_value": "active water restriction",
            },
            {
                "mouse_id": "1",
                "change_date_time": "2026-08-12T22:08:28Z",
                "new_value": "active water restriction",
                "old_value": "adlib: baseline weight establishment",
            },
            {
                "mouse_id": "1",
                "change_date_time": "2026-08-13T22:08:28Z",
                "new_value": "active water restriction",
                "old_value": "adlib: baseline weight establishment",
            },
        ]
        mapper = ProceduresMapper(
            dataverse_water_restriction=[
                WaterRestrictionModel.model_validate(r)
                for r in edge_case_response
            ],
        )
        water_restriction = mapper._map_dataverse_to_aind_water_restrictions()
        self.assertEqual(3, len(water_restriction))

    def test_map_labtracks_unknown_task_to_none(self):
        """Test mapping LabTracksTask to None"""
        task = self.labtracks_tasks[0]
        task.type_name = "Unknown Task Type"
        surgery = ProceduresMapper._map_labtracks_task_to_aind_surgery(task)
        self.assertIsNone(surgery)

    def test_map_responses_only_labtracks(self):
        """Test mapping with only LabTracks tasks"""
        mapper = ProceduresMapper(
            labtracks_tasks=self.labtracks_tasks,
            nsb_2019=[],
            nsb_2023=[],
            nsb_present=[],
            las_2020=[],
        )
        expected_subject_procedures = [
            Surgery.model_construct(
                protocol_id=None,
                start_date=date(2022, 10, 11),
                experimenter_full_name="28803",
                iacuc_protocol="2002",
                animal_weight_prior=None,
                animal_weight_post=None,
                anaesthesia=None,
                notes=None,
                procedures=[
                    Perfusion.model_construct(
                        protocol_id=None, output_specimen_ids={"115977"}
                    )
                ],
            ),
            Surgery.model_construct(
                protocol_id=None,
                start_date=date(2022, 5, 11),
                experimenter_full_name="28803",
                iacuc_protocol="2002",
                animal_weight_prior=None,
                animal_weight_post=None,
                anaesthesia=None,
                notes=None,
                procedures=[
                    RetroOrbitalInjection.model_construct(
                        injection_materials=None,
                        protocol_id=None,
                        injection_volume=None,
                        injection_eye=None,
                    )
                ],
            ),
        ]
        procedures = mapper.map_responses_to_aind_procedures("115977")
        self.assertIsInstance(procedures, Procedures)
        self.assertEqual(
            procedures.subject_procedures, expected_subject_procedures
        )

    def test_map_responses_to_aind_procedures(self):
        """Test mapping with NSB2019 and NSB2023 data"""
        mapper = ProceduresMapper(
            labtracks_tasks=self.labtracks_tasks,
            nsb_2019=self.nsb_2019,
            nsb_2023=self.nsb_2023,
            nsb_present=self.nsb_2023,
            las_2020=self.las2020,
            smartsheet_perfusion=self.perfusions_sheet,
            dataverse_water_restriction=self.dataverse_water_restriction,
            dataverse_histology=self.dataverse_histology,
        )
        procedures = mapper.map_responses_to_aind_procedures("115977")

        self.assertIsInstance(procedures, Procedures)
        self.assertEqual(procedures.subject_id, "115977")
        self.assertEqual(len(procedures.subject_procedures), 10)
        self.assertEqual(len(procedures.specimen_procedures), 4)

    def test_map_responses_no_data(self):
        """Test mapping when no data sources have content"""
        mapper = ProceduresMapper(
            labtracks_tasks=[],
            nsb_2019=[],
            nsb_2023=[],
            nsb_present=[],
            las_2020=[],
        )

        procedures = mapper.map_responses_to_aind_procedures("0")
        self.assertIsNone(procedures)

    def test_get_virus_strains(self):
        """Tests that virus strains are retrieved as expected"""
        procedures1 = Procedures(
            subject_id="000000",
            subject_procedures=[
                Surgery.model_construct(
                    procedures=[
                        NanojectInjection.model_construct(
                            injection_materials=[
                                ViralMaterial.model_construct(name="\n12345 ")
                            ]
                        ),
                        NanojectInjection.model_construct(
                            injection_materials=[
                                ViralMaterial.model_construct(name=" 67890\t")
                            ]
                        ),
                    ]
                )
            ],
        )
        procedures2 = Procedures(
            subject_id="12345",
            subject_procedures=[
                Surgery.model_construct(
                    procedures=[NanojectInjection.model_construct()]
                )
            ],
        )
        procedures3 = Procedures(
            subject_id="54321",
            subject_procedures=[
                Surgery.model_construct(
                    procedures=[
                        NanojectInjection.model_construct(
                            injection_materials=[]
                        )
                    ]
                )
            ],
        )
        procedures4 = Procedures(
            subject_id="000000", subject_procedures=[Surgery.model_construct()]
        )
        self.assertEqual(
            ProceduresMapper.get_virus_strains(procedures1), ["12345", "67890"]
        )
        self.assertEqual(ProceduresMapper.get_virus_strains(procedures2), [])
        self.assertEqual(ProceduresMapper.get_virus_strains(procedures3), [])
        self.assertEqual(ProceduresMapper.get_virus_strains(procedures4), [])

    def test_integrate_injection_materials(self):
        """Tests injection materials are integrated into procedures"""
        tars_material = ViralMaterialInformation.model_construct(
            name="rAAV-MGT_789",
            tars_identifiers=TarsVirusIdentifiers.model_construct(
                virus_tars_id="AiV456",
                plasmid_tars_alias="AiP123",
                prep_lot_number="12345",
                prep_date=date(2023, 12, 15),
                prep_type=VirusPrepType.CRUDE,
                prep_protocol="SOP#VC002",
            ),
            stock_titer=413000000000,
        )
        tars_material2 = ViralMaterialInformation.model_construct(
            name="rAAV-MGT_678",
            tars_identifiers=TarsVirusIdentifiers.model_construct(
                virus_tars_id="AiV789",
                plasmid_tars_alias="AiP456",
                prep_lot_number="67890",
                prep_date=date(2023, 12, 16),
                prep_type=VirusPrepType.CRUDE,
                prep_protocol="SOP#VC003",
            ),
            stock_titer=123000000000,
        )
        tars_mapping = {
            "12345": tars_material,
            "67890": tars_material2,
        }

        procedures = Procedures(
            subject_id="12345",
            subject_procedures=[
                Surgery.model_construct(
                    procedures=[
                        NanojectInjection.model_construct(
                            injection_materials=[
                                ViralMaterial.model_construct(
                                    name="12345", titer=413000000000
                                ),
                                ViralMaterial.model_construct(name="67890"),
                            ]
                        )
                    ]
                )
            ],
        )
        mapper = ProceduresMapper()
        merged = mapper.integrate_injection_materials_into_aind_procedures(
            procedures, tars_mapping
        )
        inj = merged.subject_procedures[0].procedures[0]
        self.assertEqual(inj.injection_materials[0].titer, 413000000000)
        self.assertEqual(
            inj.injection_materials[0].tars_identifiers.model_dump(),
            tars_material.tars_identifiers.model_dump(),
        )
        self.assertIsNone(inj.injection_materials[1].titer)

    def test_integrate_injection_materials_invalid_falls_back(self):
        """Tests invalid TARS data falls back to model_construct"""
        tars_material = ViralMaterialInformation.model_construct(
            name=None, stock_titer=413000000000
        )
        procedures = Procedures(
            subject_id="12345",
            subject_procedures=[
                Surgery.model_construct(
                    procedures=[
                        NanojectInjection.model_construct(
                            injection_materials=[
                                ViralMaterial.model_construct(
                                    name="12345", titer=1
                                )
                            ]
                        )
                    ]
                )
            ],
        )
        mapper = ProceduresMapper()
        merged = mapper.integrate_injection_materials_into_aind_procedures(
            procedures, {"12345": tars_material}
        )
        material = (
            merged.subject_procedures[0].procedures[0].injection_materials[0]
        )
        self.assertIsNone(material.name)
        self.assertEqual(material.titer, 1)

    def test_integrate_injection_materials_no_procedures(self):
        """Tests that nothing breaks if there are no procedures"""
        tars_material = ViralMaterialInformation.model_construct(
            name="rAAV-MGT_789",
            tars_identifiers=TarsVirusIdentifiers.model_construct(
                virus_tars_id="AiV456",
                plasmid_tars_alias="AiP123",
                prep_lot_number="12345",
                prep_date=date(2023, 12, 15),
                prep_type=VirusPrepType.CRUDE,
                prep_protocol="SOP#VC002",
            ),
            stock_titer=[413000000000],
        )
        tars_mapping = {"12345": tars_material}
        procedures = Procedures(
            subject_id="12345",
            subject_procedures=[
                Surgery.model_construct(experimenter_full_name="NSB-123")
            ],
        )
        mapper = ProceduresMapper()
        merged = mapper.integrate_injection_materials_into_aind_procedures(
            procedures, tars_mapping
        )
        self.assertEqual(
            merged.subject_procedures, procedures.subject_procedures
        )

    def test_integrate_protocols(self):
        """Tests that protocols are integrated into procedures as expected"""
        nano_protocol = ProtocolInformation.model_construct(
            protocol_type="Surgical Procedures",
            procedure_name="Injection Nanoject",
            protocol_name="Injection Nanoject",
            doi="dx.doi.org/some/doi/1",
            version="1.0",
            protocol_collection=None,
        )
        surgery_protocol = ProtocolInformation.model_construct(
            protocol_type="Surgical Procedures",
            procedure_name="Surgery",
            protocol_name="Surgery",
            doi="dx.doi.org/some/doi/2",
            version="1.0",
            protocol_collection=None,
        )
        nano_name = "Injection of Viral Tracers by Nanoject V.4"
        surgery_name = "General Set-Up and Take-Down for Rodent Neurosurgery"
        protocols_mapping = {
            nano_name: nano_protocol,
            surgery_name: surgery_protocol,
        }
        nanoject_inj = NanojectInjection.model_construct()
        surgery = Surgery.model_construct(
            experimenter_full_name="NSB-123", procedures=[nanoject_inj]
        )
        procedures = Procedures(
            subject_id="12345",
            subject_procedures=[surgery],
        )
        merged = ProceduresMapper().integrate_protocols_into_aind_procedures(
            procedures, protocols_mapping
        )
        self.assertEqual(
            merged.subject_procedures[0].protocol_id, "dx.doi.org/some/doi/2"
        )
        self.assertEqual(
            merged.subject_procedures[0].procedures[0].protocol_id,
            "dx.doi.org/some/doi/1",
        )

    def test_integrate_protocols_no_procedures(self):
        """Tests protocol integration when Surgery has no procedures"""
        surgery_protocol = ProtocolInformation.model_construct(
            protocol_type="Surgical Procedures",
            procedure_name="Surgery",
            protocol_name="Surgery",
            doi="dx.doi.org/some/doi/2",
            version="1.0",
            protocol_collection=None,
        )
        surgery_name = "General Set-Up and Take-Down for Rodent Neurosurgery"
        protocols_mapping = {
            surgery_name: surgery_protocol,
        }
        surgery = Surgery.model_construct(experimenter_full_name="NSB-123")
        procedures = Procedures(
            subject_id="12345", subject_procedures=[surgery]
        )
        merged = ProceduresMapper().integrate_protocols_into_aind_procedures(
            procedures, protocols_mapping
        )
        self.assertEqual(
            merged.subject_procedures[0].protocol_id, "dx.doi.org/some/doi/2"
        )

    def test_get_protocols_list(self):
        """Tests that protocols list is created as expected"""
        nanoject_inj = NanojectInjection.model_construct()
        cran = Craniotomy.model_construct(
            protective_material=ProtectiveMaterial.DURAGEL
        )
        surgery = Surgery.model_construct(procedures=[nanoject_inj, cran])
        procedures = Procedures(
            subject_id="000000", subject_procedures=[surgery]
        )
        protocols_list = ProceduresMapper().get_protocols_list(procedures)
        expected_list = [
            ProtocolNames.SURGERY.value,
            ProtocolNames.INJECTION_NANOJECT.value,
            ProtocolNames.DURAGEL_APPLICATION.value,
        ]
        self.assertEqual(expected_list, protocols_list)

    def test_get_protocols_list_missing_procedures(self):
        """Tests protocols list when Surgery has no procedures attribute"""
        surgery = Surgery.model_construct()
        procedures = Procedures(
            subject_id="000000", subject_procedures=[surgery]
        )
        protocols_list = ProceduresMapper().get_protocols_list(procedures)
        expected_list = [
            ProtocolNames.SURGERY.value,
        ]
        self.assertEqual(expected_list, protocols_list)


if __name__ == "__main__":
    unittest.main()
