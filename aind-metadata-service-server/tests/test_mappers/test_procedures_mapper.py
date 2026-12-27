"""Module to test ProceduresMapper class"""

import json
import os
import unittest
from copy import deepcopy
from datetime import date, datetime
from pathlib import Path

import pytest
from aind_data_schema.components.injection_procedures import (
    Injection,
    InjectionDynamics,
    TarsVirusIdentifiers,
    ViralMaterial,
    VirusPrepType,
)
from aind_data_schema.components.specimen_procedures import (
    SpecimenProcedure,
)
from aind_data_schema.components.subject_procedures import (
    Perfusion,
)
from aind_data_schema.components.surgery_procedures import (
    BrainInjection,
    Craniotomy,
    ProtectiveMaterial,
)
from aind_data_schema.core.procedures import (
    Procedures,
    Surgery,
)
from aind_data_schema_models.coordinates import AnatomicalRelative
from aind_data_schema_models.specimen_procedure_types import (
    SpecimenProcedureType,
)
from aind_dataverse_service_async_client.models import (
    HistologyModel,
    WaterRestrictionModel,
)
from aind_labtracks_service_async_client.models.task import (
    Task as LabTracksTask,
)
from aind_sharepoint_service_async_client.models import (
    Las2020List,
    NSB2019List,
    NSB2023List,
)
from aind_smartsheet_service_async_client.models import (
    ExaSPIMInfo,
    MouseTracker,
    PerfusionsModel,
)

from aind_metadata_service_server.mappers.emapa import get_injection_target
from aind_metadata_service_server.mappers.exaspim_procedures import (
    ExaspimProceduresMapper,
)
from aind_metadata_service_server.mappers.procedures import (
    ProceduresMapper,
    ProtocolNames,
)
from aind_metadata_service_server.models import (
    ProtocolInformation,
    ViralMaterialInformation,
)

RESOURCES_DIR = (
    Path(os.path.dirname(os.path.realpath(__file__))) / ".." / "resources"
)


class TestProceduresMapper(unittest.TestCase):
    """Test procedures mapper functionality"""

    @classmethod
    def setUpClass(cls):
        """Set up test data once for all tests"""
        # LabTracks tasks data
        cls.labtracks_tasks = [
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

        # Smartsheet perfusion data
        cls.perfusions_sheet = [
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

        # LAS2020 data
        las2020_data = {
            "FileSystemObjectType": 0,
            "Id": 6709,
            "AuthorId": 5358,
            "Protocol": "2212 - Investigating Brain States",
            "nStart_x0020_Date": "2024-06-21T07:00:00Z",
            "ReqPro1": "Tissue Collection",
            "ReqPro2": "Dosing",
            "doseRoute": "Intraperitoneal (IP)",
            "doseSub": "Heparin1000U/mL",
            "dosevolume": "70.4 uL",
            "doseduration": "30 s",
        }
        cls.las2020 = [Las2020List.model_validate(las2020_data)]

        # NSB2019 data
        nsb2019_data = {
            "FileSystemObjectType": 0,
            "Id": 5554,
            "Title": "115977INJ+HP+C",
            "IACUC_x0020_Protocol_x0020__x002": "2115",
            "Procedure": "HP+Injection+Optic Fiber Implant",
            "LabTracks_x0020_ID": "115977",
            "Date_x0020_of_x0020_Surgery": "2022-12-06T08:00:00Z",
            "Virus_x0020_M_x002f_L": "-3.3",
            "Virus_x0020_A_x002f_P": "-1.6",
            "Virus_x0020_D_x002f_V": "4.3",
            "Virus_x0020_Hemisphere": "Left",
            "Inj1Type": "Nanoject (Pressure)",
            "Inj1Vol": "400",
            "Inj1LenghtofTime": "5min",
            "Date1stInjection": "2022-12-06T08:00:00Z",
            "FirstInjectionWeightBefor": "19.1",
            "FirstInjectionWeightAfter": "19.2",
            "FirstInjectionIsoDuration": "1 hour",
            "Breg2Lamb": "4",
            "SurgeryStatus": "Ready for Feedback",
        }
        cls.nsb2019 = [NSB2019List.model_validate(nsb2019_data)]

        # NSB2023 data
        nsb2023_data = {
            "FileSystemObjectType": 0,
            "Id": 190,
            "Title": "115977Visual Ctx 2P",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "DateRangeStart": "2023-01-02T08:00:00Z",
            "Date_x0020_of_x0020_Surgery": "2022-01-03T08:00:00Z",
            "Date1stInjection": "2022-01-03T08:00:00Z",
            "LabTracks_x0020_ID1": "115977",
            "Sex": "Male",
            "Date_x0020_of_x0020_Birth": "2022-11-09T08:00:00Z",
            "Weight_x0020_before_x0020_Surger": 25.2,
            "Weight_x0020_after_x0020_Surgery": 28.2,
            "Iso_x0020_On": 1.5,
            "HPIsoLevel": 2.0,
            "Procedure": "Frontal Ctx 2P",
            "Headpost": "Visual Ctx",
            "HeadpostType": "Mesoscope",
            "CraniotomyType": "5mm",
            "AuthorId": 187,
            "SurgeryStatus": "Ready for Feedback",
        }
        cls.nsb_2023 = [NSB2023List.model_validate(nsb2023_data)]

        # ExaSPIM data
        exaspim_data = {
            "mouse_tracker_info": [
                {
                    "num": 1,
                    "virus_mix_total_volume_injected_ro_ul": "100",
                    "virus1_injection_date": "2023-03-31",
                    "virus1": "Test Virus AAV",
                    "virus1_id": "VT123",
                    "virus1_stock_titer_gc_ml": "1.0E+12",
                }
            ],
            "sample_tracking_info": [
                {
                    "sample": "115977",
                    "processing_lead": "Test Person",
                    "status": "Imaged",
                    "dcm_delipidation_start": "2023-07-20",
                    "sbip_delipidation_end": "2023-08-14",
                }
            ],
            "imaging_queue_info": [
                {
                    "sample": "115977",
                    "imaging_start_date": "2024-01-08",
                }
            ],
            "qc_sheet_info": [],
        }
        cls.smartsheet_exaspim = [ExaSPIMInfo.model_validate(exaspim_data)]

        with open(
            RESOURCES_DIR / "dataverse" / "water_restriction_response.json",
            "r",
        ) as f:
            wr_raw = json.load(f)
        cls.dataverse_water_restriction = [
            WaterRestrictionModel.model_validate(r) for r in wr_raw
        ]
        with open(
            RESOURCES_DIR / "dataverse" / "histology_response.json", "r"
        ) as f:
            histology_raw = json.load(f)
        cls.dataverse_histology = [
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
        task = deepcopy(self.labtracks_tasks[0])
        task.type_name = "Unknown Task Type"
        surgery = ProceduresMapper._map_labtracks_task_to_aind_surgery(task)
        self.assertIsNone(surgery)

    def test_map_responses_only_labtracks(self):
        """Test mapping with only LabTracks tasks"""
        mapper = ProceduresMapper(
            labtracks_tasks=self.labtracks_tasks,
            las_2020=[],
        )
        with (
            pytest.warns(
                DeprecationWarning, match="use global_coordinate_system"
            ),
            pytest.warns(UserWarning, match="Pydantic serializer warnings"),
        ):
            expected_subject_procedures = [
                Surgery.model_construct(
                    start_date=date(2022, 10, 11),
                    experimenters=["28803"],
                    iacuc_protocol="2002",
                    animal_weight_prior=None,
                    animal_weight_post=None,
                    anaesthesia=None,
                    notes=None,
                    procedures=[
                        Perfusion.model_construct(
                            output_specimen_ids=["115977"]
                        )
                    ],
                ),
                Surgery.model_construct(
                    start_date=date(2022, 5, 11),
                    experimenters=["28803"],
                    iacuc_protocol="2002",
                    animal_weight_prior=None,
                    animal_weight_post=None,
                    anaesthesia=None,
                    notes=None,
                    procedures=[
                        Injection.model_construct(
                            targeted_structure=get_injection_target(
                                "RETRO_ORBITAL"
                            ),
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
        """Test mapping with data from all sources"""
        mapper = ProceduresMapper(
            labtracks_tasks=self.labtracks_tasks,
            las_2020=self.las2020,
            nsb_2019=self.nsb2019,
            smartsheet_perfusion=self.perfusions_sheet,
            nsb_2023=self.nsb_2023,
            nsb_present=self.nsb_2023,
            smartsheet_exaspim=self.smartsheet_exaspim[0],
            dataverse_water_restriction=self.dataverse_water_restriction,
            dataverse_histology=self.dataverse_histology,
        )
        with (
            pytest.warns(
                DeprecationWarning, match="use global_coordinate_system"
            ),
            pytest.warns(UserWarning, match="Pydantic serializer warnings"),
        ):
            procedures = mapper.map_responses_to_aind_procedures("115977")

            self.assertIsInstance(procedures, Procedures)
            self.assertEqual(procedures.subject_id, "115977")
            self.assertEqual(len(procedures.subject_procedures), 10)
            self.assertEqual(len(procedures.specimen_procedures), 5)

    def test_map_responses_no_data(self):
        """Test mapping when no data sources have content"""
        mapper = ProceduresMapper(
            labtracks_tasks=[],
            las_2020=[],
            nsb_2019=[],
        )

        procedures = mapper.map_responses_to_aind_procedures("0")
        self.assertIsNone(procedures)

    def test_map_responses_skips_duplicate_nsb_rows(self):
        """Test rows duplicated in a newer NSB list are skipped"""
        mapper = ProceduresMapper(
            nsb_2019=self.nsb2019,
            nsb_2023=self.nsb_2023,
            nsb_present=self.nsb_2023,
        )
        nsb_2019_only = ProceduresMapper(nsb_2019=self.nsb2019)
        nsb_2023_only = ProceduresMapper(nsb_2023=self.nsb_2023)
        with (
            pytest.warns(
                DeprecationWarning, match="use global_coordinate_system"
            ),
            pytest.warns(UserWarning, match="Pydantic serializer warnings"),
        ):
            n_2019 = len(
                nsb_2019_only.map_responses_to_aind_procedures(
                    "115977"
                ).subject_procedures
            )
            n_2023 = len(
                nsb_2023_only.map_responses_to_aind_procedures(
                    "115977"
                ).subject_procedures
            )
            n_all = len(
                mapper.map_responses_to_aind_procedures(
                    "115977"
                ).subject_procedures
            )
            # 661790 is in NSB 2019 and NSB 2023
            n_skip_2019 = len(
                mapper.map_responses_to_aind_procedures(
                    "661790"
                ).subject_procedures
            )
            # 758901 is in NSB 2023 and NSB Present
            n_skip_2023 = len(
                mapper.map_responses_to_aind_procedures(
                    "758901"
                ).subject_procedures
            )
        self.assertEqual(n_all, n_2019 + 2 * n_2023)
        self.assertEqual(n_skip_2019, 2 * n_2023)
        self.assertEqual(n_skip_2023, n_2019 + n_2023)

    def test_map_responses_with_exaspim(self):
        """Test mapping with ExaSPIM data"""
        mapper = ProceduresMapper(
            smartsheet_exaspim=self.smartsheet_exaspim[0],
        )
        with pytest.warns(
            DeprecationWarning, match="use global_coordinate_system"
        ):
            procedures = mapper.map_responses_to_aind_procedures("115977")

        self.assertIsInstance(procedures, Procedures)
        self.assertEqual(procedures.subject_id, "115977")
        self.assertEqual(len(procedures.subject_procedures), 1)
        self.assertEqual(len(procedures.specimen_procedures), 3)

        surgery = procedures.subject_procedures[0]
        self.assertIsInstance(surgery, Surgery)
        self.assertEqual(surgery.start_date, date(2023, 3, 31))
        self.assertEqual(len(surgery.procedures), 1)

        injection = surgery.procedures[0]
        self.assertIsInstance(injection, Injection)
        self.assertEqual(len(injection.injection_materials), 1)
        self.assertEqual(
            injection.injection_materials[0].name, "Test Virus AAV"
        )

    def test_get_virus_strains(self):
        """Tests that virus strains are retrieved as expected"""
        with (
            pytest.warns(
                DeprecationWarning, match="use global_coordinate_system"
            ),
            pytest.warns(UserWarning, match="Pydantic serializer warnings"),
        ):
            procedures1 = Procedures(
                subject_id="000000",
                subject_procedures=[
                    Surgery.model_construct(
                        procedures=[
                            BrainInjection.model_construct(
                                injection_materials=[
                                    ViralMaterial.model_construct(
                                        name="\n12345 "
                                    )
                                ]
                            ),
                            BrainInjection.model_construct(
                                injection_materials=[
                                    ViralMaterial.model_construct(
                                        name=" 67890\t"
                                    )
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
                        procedures=[BrainInjection.model_construct()]
                    )
                ],
            )
            procedures3 = Procedures(
                subject_id="54321",
                subject_procedures=[
                    Surgery.model_construct(
                        procedures=[
                            BrainInjection.model_construct(
                                injection_materials=[]
                            )
                        ]
                    )
                ],
            )
            procedures4 = Procedures(
                subject_id="000000",
                subject_procedures=[Surgery.model_construct()],
            )

            self.assertEqual(
                ProceduresMapper.get_virus_strains(procedures1),
                ["12345", "67890"],
            )
            self.assertEqual(
                ProceduresMapper.get_virus_strains(procedures2), []
            )
            self.assertEqual(
                ProceduresMapper.get_virus_strains(procedures3), []
            )
            self.assertEqual(
                ProceduresMapper.get_virus_strains(procedures4), []
            )

    def test_tars_lookup_uses_prep_lot_number(self):
        """Tests materials named by construct are looked up by prep lot"""
        exaspim_material = ViralMaterial(
            name="Ef1a-fDOI-eGFP PHP.eB",
            tars_identifiers=TarsVirusIdentifiers(
                virus_tars_id="VT1612g", prep_lot_number=" VT1612g"
            ),
            titer=135000000000000,
        )
        las_material = ViralMaterial.model_construct(name="12345")
        procedures = Procedures.model_construct(
            subject_id="000000",
            subject_procedures=[
                Surgery.model_construct(
                    procedures=[
                        Injection.model_construct(
                            injection_materials=[
                                exaspim_material,
                                las_material,
                            ]
                        )
                    ]
                )
            ],
        )
        self.assertEqual(
            ["VT1612g", "12345"],
            ProceduresMapper.get_virus_strains(procedures),
        )

        tars_info = ViralMaterialInformation(
            name="rAAV-Ef1a-fDOI-eGFP",
            tars_identifiers=TarsVirusIdentifiers(
                virus_tars_id="AiV456",
                plasmid_tars_alias=["AiP123"],
                prep_lot_number="VT1612g",
                prep_date=date(2023, 12, 15),
            ),
        )
        mapper = ProceduresMapper()
        updated = mapper.integrate_injection_materials_into_aind_procedures(
            procedures, {"VT1612g": tars_info}
        )
        material, unchanged = (
            updated.subject_procedures[0].procedures[0].injection_materials
        )
        self.assertEqual("rAAV-Ef1a-fDOI-eGFP", material.name)
        self.assertEqual(
            ["AiP123"], material.tars_identifiers.plasmid_tars_alias
        )
        self.assertEqual(
            date(2023, 12, 15), material.tars_identifiers.prep_date
        )
        self.assertEqual(135000000000000, material.titer)
        self.assertIs(las_material, unchanged)

    def test_integrate_injection_materials(self):
        """Tests injection materials are integrated into procedures"""
        tars_material = ViralMaterialInformation(
            name="rAAV-MGT_789",
            tars_identifiers=TarsVirusIdentifiers(
                virus_tars_id="AiV456",
                plasmid_tars_alias=["AiP123"],
                prep_lot_number="12345",
                prep_date=date(2023, 12, 15),
                prep_type=VirusPrepType.CRUDE,
                prep_protocol="SOP#VC002",
            ),
            stock_titer=413000000000,
        )
        tars_material2 = ViralMaterialInformation(
            name="rAAV-MGT_678",
            tars_identifiers=TarsVirusIdentifiers(
                virus_tars_id="AiV789",
                plasmid_tars_alias=["AiP456"],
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

        mapper = ProceduresMapper()
        with (
            pytest.warns(
                DeprecationWarning, match="use global_coordinate_system"
            ),
            pytest.warns(UserWarning, match="Pydantic serializer warnings"),
        ):
            procedures = Procedures(
                subject_id="12345",
                subject_procedures=[
                    Surgery.model_construct(
                        procedures=[
                            BrainInjection.model_construct(
                                injection_materials=[
                                    ViralMaterial.model_construct(
                                        name="12345", titer=413000000000
                                    ),
                                    ViralMaterial.model_construct(
                                        name="67890"
                                    ),
                                ]
                            )
                        ]
                    )
                ],
            )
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

    def test_integrate_injection_materials_keeps_source_name(self):
        """Tests the source name is kept when TARS has no name"""
        tars_material = ViralMaterialInformation.model_construct(
            name=None, stock_titer=413000000000
        )
        mapper = ProceduresMapper()
        with (
            pytest.warns(
                DeprecationWarning, match="use global_coordinate_system"
            ),
            pytest.warns(UserWarning, match="Pydantic serializer warnings"),
        ):
            procedures = Procedures(
                subject_id="12345",
                subject_procedures=[
                    Surgery.model_construct(
                        procedures=[
                            BrainInjection.model_construct(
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
            merged = mapper.integrate_injection_materials_into_aind_procedures(
                procedures, {"12345": tars_material}
            )
            material = (
                merged.subject_procedures[0]
                .procedures[0]
                .injection_materials[0]
            )
            self.assertEqual(material.name, "12345")
            self.assertEqual(material.titer, 1)

    def test_integrate_injection_materials_invalid_falls_back(self):
        """Tests invalid TARS data falls back to model_construct"""
        tars_material = ViralMaterialInformation.model_construct(
            name=None, stock_titer=413000000000
        )
        ids = TarsVirusIdentifiers.model_construct(prep_lot_number="12345")
        mapper = ProceduresMapper()
        with (
            pytest.warns(
                DeprecationWarning, match="use global_coordinate_system"
            ),
            pytest.warns(UserWarning, match="Pydantic serializer warnings"),
        ):
            procedures = Procedures(
                subject_id="12345",
                subject_procedures=[
                    Surgery.model_construct(
                        procedures=[
                            BrainInjection.model_construct(
                                injection_materials=[
                                    ViralMaterial.model_construct(
                                        name=None,
                                        titer=1,
                                        tars_identifiers=ids,
                                    )
                                ]
                            )
                        ]
                    )
                ],
            )
            merged = mapper.integrate_injection_materials_into_aind_procedures(
                procedures, {"12345": tars_material}
            )
            material = (
                merged.subject_procedures[0]
                .procedures[0]
                .injection_materials[0]
            )
            self.assertIsNone(material.name)
            self.assertEqual(material.titer, 1)

    def test_integrate_injection_materials_no_procedures(self):
        """Tests that nothing breaks if there are no procedures"""
        tars_material = ViralMaterialInformation(
            name="rAAV-MGT_789",
            tars_identifiers=TarsVirusIdentifiers(
                virus_tars_id="AiV456",
                plasmid_tars_alias=["AiP123"],
                prep_lot_number="12345",
                prep_date=date(2023, 12, 15),
                prep_type=VirusPrepType.CRUDE,
                prep_protocol="SOP#VC002",
            ),
            stock_titer=413000000000,
        )
        tars_mapping = {"12345": tars_material}
        mapper = ProceduresMapper()
        with (
            pytest.warns(
                DeprecationWarning, match="use global_coordinate_system"
            ),
            pytest.warns(UserWarning, match="Pydantic serializer warnings"),
        ):
            procedures = Procedures(
                subject_id="12345",
                subject_procedures=[
                    Surgery.model_construct(experimenter_full_name="NSB-123")
                ],
            )
            merged = mapper.integrate_injection_materials_into_aind_procedures(
                procedures, tars_mapping
            )
            self.assertEqual(
                merged.subject_procedures, procedures.subject_procedures
            )

    def test_integrate_protocols(self):
        """Tests that protocols are integrated into procedures as expected"""
        nano_protocol = ProtocolInformation(
            protocol_type="Surgical Procedures",
            procedure_name="Injection Nanoject",
            protocol_name="Injection Nanoject",
            doi="dx.doi.org/some/doi/1",
            version=1.0,
            protocol_collection=None,
        )
        surgery_protocol = ProtocolInformation.model_construct(
            protocol_type="Surgical Procedures",
            procedure_name="Surgery",
            protocol_name="Surgery",
            doi="dx.doi.org/some/doi/2",
            version=None,
            protocol_collection=None,
        )
        nano_name = "Injection of Viral Tracers by Nanoject V.4"
        surgery_name = "General Set-Up and Take-Down for Rodent Neurosurgery"
        protocols_mapping = {
            nano_name: nano_protocol,
            surgery_name: surgery_protocol,
        }
        dynamics = InjectionDynamics.model_construct(
            volume=50,
        )
        nanoject_inj = BrainInjection.model_construct(dynamics=[dynamics])
        surgery = Surgery.model_construct(
            experimenters=["NSB-123"], procedures=[nanoject_inj]
        )
        procedures = Procedures.model_construct(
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
        surgery = Surgery.model_construct(experimenters=["NSB-123"])
        procedures = Procedures.model_construct(
            subject_id="12345", subject_procedures=[surgery]
        )
        merged = ProceduresMapper().integrate_protocols_into_aind_procedures(
            procedures, protocols_mapping
        )
        self.assertEqual(
            merged.subject_procedures[0].protocol_id, "dx.doi.org/some/doi/2"
        )

    def test_integrate_protocols_no_experimenter(self):
        """Tests a Surgery with experimenters [None] is left unchanged"""
        surgery = Surgery.model_construct(
            experimenters=[None], protocol_id=None
        )
        procedures = Procedures.model_construct(
            subject_id="12345", subject_procedures=[surgery]
        )
        merged = ProceduresMapper().integrate_protocols_into_aind_procedures(
            procedures, {}
        )
        self.assertIsNone(merged.subject_procedures[0].protocol_id)

    def test_get_protocols_list(self):
        """Tests that protocols list is created as expected"""
        ionto_inj = BrainInjection.model_construct(
            dynamics=[InjectionDynamics.model_construct(injection_current=50)]
        )
        cran = Craniotomy.model_construct(
            protective_material=ProtectiveMaterial.DURAGEL
        )
        surgery = Surgery.model_construct(procedures=[ionto_inj, cran])
        procedures = Procedures.model_construct(
            subject_id="000000", subject_procedures=[surgery]
        )
        protocols_list = ProceduresMapper().get_protocols_list(procedures)
        expected_list = [
            ProtocolNames.SURGERY.value,
            ProtocolNames.INJECTION_IONTOPHORESIS.value,
            ProtocolNames.DURAGEL_APPLICATION.value,
        ]
        self.assertEqual(expected_list, protocols_list)

    def test_get_protocols_list_missing_procedures(self):
        """Tests protocols list when Surgery has no procedures attribute"""
        with (
            pytest.warns(
                DeprecationWarning, match="use global_coordinate_system"
            ),
            pytest.warns(UserWarning, match="Pydantic serializer warnings"),
        ):
            surgery = Surgery.model_construct()
            procedures = Procedures(
                subject_id="000000", subject_procedures=[surgery]
            )
            protocols_list = ProceduresMapper().get_protocols_list(procedures)
            expected_list = [
                ProtocolNames.SURGERY.value,
            ]
            self.assertEqual(expected_list, protocols_list)

    def test_map_responses_to_aind_procedures_exception(self):
        """Test mapping when ValidationError raised"""
        mapper = ProceduresMapper(
            labtracks_tasks=[],
            las_2020=[],
            nsb_2019=self.nsb2019,
            nsb_2023=[],
            nsb_present=[],
        )
        procedures = mapper.map_responses_to_aind_procedures(subject_id=None)
        self.assertEqual(procedures.subject_id, None)

    def test_get_specimen_procedure_protocol_names_delipidation(self):
        """Test protocol names for delipidation specimen procedure"""

        specimen_proc = SpecimenProcedure.model_construct(
            procedure_type=SpecimenProcedureType.DELIPIDATION
        )
        protocol_names = (
            ProceduresMapper._get_specimen_procedure_protocol_names(
                specimen_proc
            )
        )

        self.assertEqual(len(protocol_names), 2)
        self.assertIn(ProtocolNames.DELIPIDATION_V2.value, protocol_names)
        self.assertIn(ProtocolNames.SBIP_DELIPIDATION_V2.value, protocol_names)

    def test_get_specimen_procedure_protocol_names_immunolabeling(self):
        """Test protocol names for immunolabeling specimen procedure"""

        specimen_proc = SpecimenProcedure.model_construct(
            procedure_type=SpecimenProcedureType.IMMUNOLABELING
        )
        protocol_names = (
            ProceduresMapper._get_specimen_procedure_protocol_names(
                specimen_proc
            )
        )

        self.assertEqual(len(protocol_names), 1)
        self.assertEqual(protocol_names[0], ProtocolNames.IMMUNOLABELING.value)

    def test_get_specimen_procedure_protocol_names_gelation(self):
        """Test protocol names for gelation specimen procedure"""

        specimen_proc = SpecimenProcedure.model_construct(
            procedure_type=SpecimenProcedureType.GELATION
        )
        protocol_names = (
            ProceduresMapper._get_specimen_procedure_protocol_names(
                specimen_proc
            )
        )

        self.assertEqual(len(protocol_names), 1)
        self.assertEqual(
            protocol_names[0], ProtocolNames.GELATION_DIGESTION.value
        )

    def test_get_specimen_procedure_protocol_names_expansion(self):
        """Test protocol names for expansion specimen procedure"""

        specimen_proc = SpecimenProcedure.model_construct(
            procedure_type=SpecimenProcedureType.EXPANSION
        )
        protocol_names = (
            ProceduresMapper._get_specimen_procedure_protocol_names(
                specimen_proc
            )
        )

        self.assertEqual(len(protocol_names), 1)
        self.assertEqual(
            protocol_names[0], ProtocolNames.EXPANSION_MOUNTING.value
        )

    def test_get_specimen_procedure_protocol_names_mounting(self):
        """Test protocol names for mounting specimen procedure"""

        specimen_proc = SpecimenProcedure.model_construct(
            procedure_type=SpecimenProcedureType.MOUNTING
        )
        protocol_names = (
            ProceduresMapper._get_specimen_procedure_protocol_names(
                specimen_proc
            )
        )

        self.assertEqual(len(protocol_names), 1)
        self.assertEqual(
            protocol_names[0], ProtocolNames.EXPANSION_MOUNTING.value
        )

    def test_get_specimen_procedure_protocol_names_unknown_type(self):
        """Test protocol names for unknown specimen procedure type"""

        specimen_proc = SpecimenProcedure.model_construct(procedure_type=None)
        protocol_names = (
            ProceduresMapper._get_specimen_procedure_protocol_names(
                specimen_proc
            )
        )

        self.assertEqual(len(protocol_names), 0)

    def test_get_protocols_list_with_specimen_procedures(self):
        """Test get_protocols_list includes specimen procedure protocols"""

        delipidation = SpecimenProcedure.model_construct(
            procedure_type=SpecimenProcedureType.DELIPIDATION
        )
        immunolabeling = SpecimenProcedure.model_construct(
            procedure_type=SpecimenProcedureType.IMMUNOLABELING
        )
        gelation = SpecimenProcedure.model_construct(
            procedure_type=SpecimenProcedureType.GELATION
        )

        procedures = Procedures.model_construct(
            subject_id="123",
            subject_procedures=[],
            specimen_procedures=[delipidation, immunolabeling, gelation],
        )

        protocol_list = ProceduresMapper().get_protocols_list(procedures)
        self.assertIn(ProtocolNames.DELIPIDATION_V2.value, protocol_list)
        self.assertIn(ProtocolNames.SBIP_DELIPIDATION_V2.value, protocol_list)
        self.assertIn(ProtocolNames.IMMUNOLABELING.value, protocol_list)
        self.assertIn(ProtocolNames.GELATION_DIGESTION.value, protocol_list)
        self.assertIn(ProtocolNames.GELATIN_PREVIOUS.value, protocol_list)

    def test_get_protocols_list_no_specimen_procedures(self):
        """Test get_protocols_list no specimen procedures"""
        procedures = Procedures.model_construct(
            subject_id="123", subject_procedures=[], specimen_procedures=[]
        )
        protocol_list = ProceduresMapper().get_protocols_list(procedures)
        self.assertNotIn(ProtocolNames.GELATIN_PREVIOUS.value, protocol_list)

    def test_integrate_protocols_with_specimen_procedures(self):
        """Test protocol integration for specimen procedures"""

        delipidation = SpecimenProcedure.model_construct(
            procedure_type=SpecimenProcedureType.DELIPIDATION,
            specimen_id="123",
        )
        immunolabeling = SpecimenProcedure.model_construct(
            procedure_type=SpecimenProcedureType.IMMUNOLABELING,
            specimen_id="123",
        )

        delip_protocol = ProtocolInformation.model_construct(
            doi="dx.doi.org/delip/v2"
        )
        sbip_protocol = ProtocolInformation.model_construct(
            doi="dx.doi.org/sbip/v2"
        )
        immuno_protocol = ProtocolInformation.model_construct(
            doi="dx.doi.org/immuno"
        )
        overview_protocol = ProtocolInformation.model_construct(
            doi="dx.doi.org/overview"
        )

        protocols_mapping = {
            ProtocolNames.DELIPIDATION_V2.value: delip_protocol,
            ProtocolNames.SBIP_DELIPIDATION_V2.value: sbip_protocol,
            ProtocolNames.IMMUNOLABELING.value: immuno_protocol,
            ProtocolNames.GELATIN_PREVIOUS.value: overview_protocol,
        }

        procedures = Procedures.model_construct(
            subject_id="123",
            subject_procedures=[],
            specimen_procedures=[delipidation, immunolabeling],
        )

        merged = ProceduresMapper().integrate_protocols_into_aind_procedures(
            procedures, protocols_mapping
        )

        self.assertEqual(len(merged.specimen_procedures[0].protocol_id), 2)
        self.assertIn(
            "dx.doi.org/delip/v2", merged.specimen_procedures[0].protocol_id
        )
        self.assertIn(
            "dx.doi.org/sbip/v2", merged.specimen_procedures[0].protocol_id
        )
        self.assertEqual(len(merged.specimen_procedures[1].protocol_id), 1)
        self.assertEqual(
            merged.specimen_procedures[1].protocol_id[0], "dx.doi.org/immuno"
        )
        self.assertIn("Overview protocol: dx.doi.org/overview", merged.notes)

    def test_integrate_protocols_specimen_no_matching_protocols(self):
        """Test protocol integration when no specimen protocols are found."""

        expansion = SpecimenProcedure.model_construct(
            procedure_type=SpecimenProcedureType.EXPANSION, specimen_id="123"
        )
        protocols_mapping = {}

        procedures = Procedures.model_construct(
            subject_id="123",
            subject_procedures=[],
            specimen_procedures=[expansion],
        )

        merged = ProceduresMapper().integrate_protocols_into_aind_procedures(
            procedures, protocols_mapping
        )

        protocol_id = getattr(
            merged.specimen_procedures[0], "protocol_id", None
        )
        self.assertTrue(protocol_id is None or protocol_id == [])

    def test_integrate_protocols_overview_appends_to_existing_notes(self):
        """Test overview protocol appends to existing notes"""

        mounting = SpecimenProcedure.model_construct(
            procedure_type=SpecimenProcedureType.MOUNTING, specimen_id="123"
        )

        overview_protocol = ProtocolInformation.model_construct(
            doi="dx.doi.org/overview"
        )

        protocols_mapping = {
            ProtocolNames.GELATIN_PREVIOUS.value: overview_protocol,
        }

        procedures = Procedures.model_construct(
            subject_id="123",
            subject_procedures=[],
            specimen_procedures=[mounting],
            notes="Existing note",
        )

        merged = ProceduresMapper().integrate_protocols_into_aind_procedures(
            procedures, protocols_mapping
        )

        self.assertIn("Existing note", merged.notes)
        self.assertIn("Overview protocol: dx.doi.org/overview", merged.notes)
        self.assertIn(";", merged.notes)


class TestMergeROInjections(unittest.TestCase):
    """Tests merging RO injections reported by more than one source"""

    RO = get_injection_target("RETRO_ORBITAL")
    IP = get_injection_target("INTRAPERITONEAL")
    DAY = date(2023, 6, 12)

    def labtracks(self, start_date=DAY):
        """Surgery like the LabTracks RO mapping"""
        return Surgery.model_construct(
            start_date=start_date,
            experimenters=["1234"],
            procedures=[Injection.model_construct(targeted_structure=self.RO)],
        )

    def las(self, start_date=DAY, ro=True, ip=False):
        """Surgery like the LAS 2020 mapping"""
        procedures = []
        if ip:
            procedures.append(
                Injection.model_construct(targeted_structure=self.IP)
            )
        if ro:
            procedures.append(
                Injection.model_construct(
                    targeted_structure=self.RO,
                    injection_materials=[],
                    dynamics=[
                        InjectionDynamics.model_construct(
                            profile="Bolus", volume=None, volume_unit="µL"
                        )
                    ],
                    relative_position=[AnatomicalRelative.LEFT],
                )
            )
        return Surgery.model_construct(
            start_date=start_date,
            experimenters=["LAS"],
            ethics_review_id="2115",
            procedures=procedures,
        )

    def exaspim(self, start_date=DAY):
        """Surgery from the ExaSPIM RO mapping"""
        tracker = MouseTracker.model_validate(
            {
                "num": 1,
                "virus_mix_total_volume_injected_ro_ul": "100",
                "virus1": "Ef1a-fDOI-eGFP PHP.eB",
                "virus1_id": "VT1612g",
                "virus1_injection_date": start_date.isoformat(),
                "virus2": "CAG-FLEX-tdTom PHP.eB",
                "virus2_id": "v162851",
                "virus2_injection_date": start_date.isoformat(),
            }
        )
        return ExaspimProceduresMapper().build_ro_injection_surgeries(tracker)[
            0
        ]

    @staticmethod
    def merge(labtracks=(), las_2020=(), exaspim=(), others=()):
        """Run the merge on surgeries listed in mapping order"""
        procedures = [*labtracks, *las_2020, *others, *exaspim]
        return ProceduresMapper._merge_ro_injections(
            procedures,
            labtracks=list(labtracks),
            las_2020=list(las_2020),
            exaspim=list(exaspim),
        )

    def test_labtracks_and_las(self):
        """Tests the LAS 2020 surgery is kept with the eye"""
        las = self.las()
        with self.assertLogs(level="INFO"):
            merged = self.merge(labtracks=[self.labtracks()], las_2020=[las])
        self.assertEqual(1, len(merged))
        self.assertEqual("2115", merged[0].ethics_review_id)
        injection = merged[0].procedures[0]
        self.assertEqual(self.RO, injection.targeted_structure)
        self.assertEqual(
            [AnatomicalRelative.LEFT], injection.relative_position
        )
        # The input surgery is not changed
        self.assertIsNot(las, merged[0])

    def test_all_three_sources(self):
        """Tests ExaSPIM materials and volume fill in the LAS surgery"""
        merged = self.merge(
            labtracks=[self.labtracks()],
            las_2020=[self.las()],
            exaspim=[self.exaspim()],
        )
        self.assertEqual(1, len(merged))
        self.assertEqual("2115", merged[0].ethics_review_id)
        injection = merged[0].procedures[0]
        self.assertIsInstance(injection, Injection)
        self.assertEqual(
            ["VT1612g", "v162851"],
            [
                m.tars_identifiers.virus_tars_id
                for m in injection.injection_materials
            ],
        )
        self.assertEqual(1, len(injection.dynamics))
        self.assertEqual(100000.0, injection.dynamics[0].volume)
        self.assertEqual(
            [AnatomicalRelative.LEFT], injection.relative_position
        )

    def test_labtracks_and_exaspim(self):
        """Tests the LabTracks surgery is kept with ExaSPIM details"""
        merged = self.merge(
            labtracks=[self.labtracks()], exaspim=[self.exaspim()]
        )
        self.assertEqual(1, len(merged))
        self.assertEqual(["1234"], merged[0].experimenters)
        injection = merged[0].procedures[0]
        self.assertEqual(2, len(injection.injection_materials))
        self.assertIsNone(injection.relative_position)

    def test_exaspim_viruses_on_two_dates(self):
        """Tests each ExaSPIM RO date merges with its own LabTracks task"""
        later = date(2023, 6, 26)
        tracker = MouseTracker.model_validate(
            {
                "num": 1,
                "virus_mix_total_volume_injected_ro_ul": "100",
                "virus1": "Ef1a-fDOI-eGFP PHP.eB",
                "virus1_injection_date": self.DAY.isoformat(),
                "virus2": "CAG-FLEX-tdTom PHP.eB",
                "virus2_injection_date": later.isoformat(),
            }
        )
        exaspim = ExaspimProceduresMapper().build_ro_injection_surgeries(
            tracker
        )
        merged = self.merge(
            labtracks=[self.labtracks(), self.labtracks(later)],
            exaspim=exaspim,
        )
        self.assertEqual([self.DAY, later], [s.start_date for s in merged])
        self.assertEqual(
            [["Ef1a-fDOI-eGFP PHP.eB"], ["CAG-FLEX-tdTom PHP.eB"]],
            [
                [m.name for m in s.procedures[0].injection_materials]
                for s in merged
            ],
        )

    def test_las_ip_and_ro_kept_together(self):
        """Tests only the RO injection in a LAS surgery is replaced"""
        merged = self.merge(
            labtracks=[self.labtracks()],
            las_2020=[self.las(ip=True)],
            exaspim=[self.exaspim()],
        )
        self.assertEqual(1, len(merged))
        ip, ro = merged[0].procedures
        self.assertEqual(self.IP, ip.targeted_structure)
        self.assertEqual(2, len(ro.injection_materials))

    def test_not_merged(self):
        """Tests surgeries that don't match are returned unchanged"""
        perfusion = Surgery.model_construct(
            start_date=self.DAY, procedures=[Perfusion.model_construct()]
        )
        cases = {
            "same-day IP and RO": dict(
                labtracks=[self.labtracks()],
                las_2020=[self.las(ro=False, ip=True)],
            ),
            "different dates": dict(
                labtracks=[self.labtracks(date(2023, 6, 13))],
                las_2020=[self.las()],
                exaspim=[self.exaspim(date(2023, 6, 14))],
            ),
            "two LabTracks RO injections": dict(
                labtracks=[self.labtracks(), self.labtracks()],
                las_2020=[self.las()],
            ),
            "one source only": dict(
                exaspim=[self.exaspim()], others=[perfusion]
            ),
        }
        for name, kwargs in cases.items():
            with self.subTest(name):
                expected = [
                    *kwargs.get("labtracks", []),
                    *kwargs.get("las_2020", []),
                    *kwargs.get("others", []),
                    *kwargs.get("exaspim", []),
                ]
                merged = self.merge(**kwargs)
                self.assertEqual(len(expected), len(merged))
                for e, m in zip(expected, merged):
                    self.assertIs(e, m)

    def test_order_is_kept(self):
        """Tests other procedures keep their place"""
        perfusion = Surgery.model_construct(
            start_date=self.DAY, procedures=[Perfusion.model_construct()]
        )
        merged = self.merge(
            labtracks=[self.labtracks()],
            las_2020=[self.las()],
            others=[perfusion],
        )
        self.assertEqual(2, len(merged))
        self.assertEqual("2115", merged[0].ethics_review_id)
        self.assertIs(perfusion, merged[1])


if __name__ == "__main__":
    unittest.main()
