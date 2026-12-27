"""Tests NSB 2023 data model is parsed correctly"""

import json
import os
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
from typing import Callable, List, Optional
from unittest import TestCase
from unittest import main as unittest_main

import pytest
from aind_data_schema.components.coordinates import (
    Axis,
    AxisName,
    CoordinateSystem,
    CoordinateSystemLibrary,
    Direction,
    ReferenceCoordinateSystem,
    Rotation,
    Translation,
)
from aind_data_schema.components.devices import Device, FiberProbe
from aind_data_schema.components.injection_procedures import (
    NonViralMaterial,
    ViralMaterial,
)
from aind_data_schema.components.subject_procedures import Surgery
from aind_data_schema.components.surgery_procedures import (
    BrainInjection,
    Craniotomy,
    CraniotomyType,
    DeviceImplant,
    Headframe,
    ProbeImplant,
)
from aind_data_schema_models.brain_atlas import BrainStructureModel
from aind_data_schema_models.coordinates import AnatomicalRelative, Origin
from aind_data_schema_models.mouse_anatomy import MouseAnatomyModel
from aind_data_schema_models.organizations import Organization
from aind_data_schema_models.registries import Registry
from aind_data_schema_models.units import AngleUnit, SizeUnit, TimeUnit
from aind_sharepoint_service_async_client.models.nsb2023_list import (
    NSB2023List,
)

from aind_metadata_service_server.mappers.nsb2023 import (
    FIBER_PROBE_RSA,
    FRONTNASAL_SUTURE_AR,
    BurrHoleInfo,
    BurrHoleProcedure,
    During,
    FiberType,
    HeadframeMaterial,
    HeadPost,
    HeadPostInfo,
    HeadPostType,
    InjectableMaterial,
    InjectionType,
    MappedNSBList,
)

TEST_DIR = Path(os.path.dirname(os.path.realpath(__file__))) / ".."
TEST_EXAMPLES = (
    TEST_DIR / "resources" / "nsb2023" / "nsb2023_string_entries.json"
)


class TestNSB2023BasicMapping(TestCase):
    """Tests basic NSB2023 mapping functionality"""

    @classmethod
    def setUpClass(cls):
        """Create test data once for all tests"""
        cls.basic_nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 1,
            "Date_x0020_of_x0020_Surgery": "2022-01-03",
            "Weight_x0020_before_x0020_Surger": 25.2,
            "Weight_x0020_after_x0020_Surgery": 28.2,
            "HpWorkStation": "SWS 4",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "Breg2Lamb": -4.5,
            "Protocol": "2119 - Training and qualification of animal users",
            "SurgeryStatus": "Ready for Feedback",
        }
        cls.nsb_model = NSB2023List.model_validate(cls.basic_nsb_data)
        cls.mapper = MappedNSBList(nsb=cls.nsb_model)

    def test_map_experimenter_full_name(self):
        """Test experimenter name mapping"""
        name = MappedNSBList.aind_experimenter_full_name("2846")
        no_name = MappedNSBList.aind_experimenter_full_name(None)
        self.assertEqual(name, "NSB-2846")
        self.assertEqual(no_name, "NSB")

    def test_map_iacuc_protocol(self):
        """Test IACUC protocol mapping"""
        self.assertEqual("2103", self.mapper.aind_iacuc_protocol)
        self.assertEqual("2119", self.mapper.aind_protocol)

    def test_map_surgery_date(self):
        """Test surgery date mapping"""
        self.assertIsNotNone(self.mapper.aind_date_of_surgery)
        self.assertEqual(str(self.mapper.aind_date_of_surgery), "2022-01-03")

    def test_map_animal_weights(self):
        """Test animal weight mappings"""
        self.assertEqual(self.mapper.aind_weight_before_surger, 25.2)
        self.assertEqual(self.mapper.aind_weight_after_surgery, 28.2)

    def test_map_workstation_id(self):
        """Test workstation ID mapping"""
        self.assertEqual(self.mapper.aind_hp_work_station, "SWS 4")

    def test_map_bregma_lambda_distance(self):
        """Test bregma-lambda distance returns absolute value"""
        self.assertEqual(self.mapper.aind_breg2_lamb, 4.5)


class TestNSB2023HeadframeMapping(TestCase):
    """Tests headframe procedure mapping"""

    @classmethod
    def setUpClass(cls):
        """Create test data once for all tests"""
        cls.headframe_data = {
            "FileSystemObjectType": 0,
            "Id": 2,
            "Headpost": "Visual Ctx",
            "HeadpostType": "Mesoscope",
            "Headpost_x0020_Perform_x0020_Dur": "Initial Surgery",
            "Procedure": "Stereotaxic Injection (with Headpost)",
            "Date_x0020_of_x0020_Surgery": "2022-01-03",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "SurgeryStatus": "Ready for Feedback",
        }
        cls.nsb_model = NSB2023List.model_validate(cls.headframe_data)
        cls.mapper = MappedNSBList(nsb=cls.nsb_model)

    def test_from_hp_and_hp_type(self):
        """Tests mapping of headpost information with all combinations"""
        # Test case 1: Visual Ctx with Mesoscope
        hp_info = HeadPostInfo.from_hp_and_hp_type(
            HeadPost.VISUAL_CTX, HeadPostType.MESOSCOPE
        )
        self.assertEqual(hp_info.headframe_type, "Visual Ctx")
        self.assertEqual(hp_info.headframe_part_number, "0160-100-10")
        self.assertEqual(hp_info.well_type, "Mesoscope")
        self.assertEqual(hp_info.well_part_number, "0160-200-20")
        self.assertIsNone(hp_info.headframe_material)

        # Test case 2: WHC NP with WHC NP well
        hp_info = HeadPostInfo.from_hp_and_hp_type(
            HeadPost.WHC_NP, HeadPostType.WHC_NP
        )
        self.assertEqual(hp_info.headframe_type, "WHC NP")
        self.assertEqual(hp_info.headframe_part_number, "0160-100-42")
        self.assertEqual(hp_info.well_type, "WHC NP")
        self.assertEqual(hp_info.well_part_number, "0160-055-08")

        # Test case 3: WHC 2P with WHC 2P well
        hp_info = HeadPostInfo.from_hp_and_hp_type(
            HeadPost.WHC_2P, HeadPostType.WHC_2P
        )
        self.assertEqual(hp_info.headframe_type, "WHC 2P")
        self.assertEqual(hp_info.headframe_part_number, "0160-100-45")
        self.assertEqual(hp_info.well_type, "WHC 2P")
        self.assertEqual(hp_info.well_part_number, "0160-200-62")

        # Test case 4: Frontal Ctx with CAM
        hp_info = HeadPostInfo.from_hp_and_hp_type(
            HeadPost.FRONTAL_CTX, HeadPostType.CAM
        )
        self.assertEqual(hp_info.headframe_type, "Frontal Ctx")
        self.assertEqual(hp_info.headframe_part_number, "0160-100-46")
        self.assertEqual(hp_info.well_type, "Scientifica (CAM)")
        self.assertEqual(hp_info.well_part_number, "Rev A")

        # Test case 5: Motor Ctx with Neuropixel
        hp_info = HeadPostInfo.from_hp_and_hp_type(
            HeadPost.MOTOR_CTX, HeadPostType.NEUROPIXEL
        )
        self.assertEqual(hp_info.headframe_type, "Motor Ctx")
        self.assertEqual(hp_info.headframe_part_number, "0160-100-51")
        self.assertEqual(hp_info.well_type, "Neuropixel")
        self.assertEqual(hp_info.well_part_number, "0160-200-36")

        # Test case 6: DHC with DHC Well (special case with Titanium material)
        hp_info = HeadPostInfo.from_hp_and_hp_type(
            HeadPost.DHC, HeadPostType.DHC_WELL
        )
        self.assertEqual(hp_info.headframe_type, "DHC")
        self.assertEqual(hp_info.headframe_part_number, "0160-100-57")
        self.assertEqual(
            hp_info.headframe_material, HeadframeMaterial.TITANIUM
        )
        self.assertEqual(hp_info.well_type, "DHC well")
        self.assertEqual(hp_info.well_part_number, "0160-075-01")

        # Test case 7: Both None
        hp_info = HeadPostInfo.from_hp_and_hp_type(None, None)
        self.assertIsNone(hp_info.headframe_type)
        self.assertIsNone(hp_info.headframe_part_number)
        self.assertIsNone(hp_info.well_type)
        self.assertIsNone(hp_info.well_part_number)
        self.assertIsNone(hp_info.headframe_material)

        # Test case 8: Only headpost provided, no well type
        hp_info = HeadPostInfo.from_hp_and_hp_type(HeadPost.VISUAL_CTX, None)
        self.assertEqual(hp_info.headframe_type, "Visual Ctx")
        self.assertEqual(hp_info.headframe_part_number, "0160-100-10")
        self.assertIsNone(hp_info.well_type)
        self.assertIsNone(hp_info.well_part_number)

        # Test case 9: Only well type provided, no headpost
        hp_info = HeadPostInfo.from_hp_and_hp_type(
            None, HeadPostType.MESOSCOPE
        )
        self.assertIsNone(hp_info.headframe_type)
        self.assertIsNone(hp_info.headframe_part_number)
        self.assertEqual(hp_info.well_type, "Mesoscope")
        self.assertEqual(hp_info.well_part_number, "0160-200-20")

    def test_map_headframe_type(self):
        """Test Visual Ctx headframe type mapping"""
        self.assertEqual(self.mapper.aind_headpost, HeadPost.VISUAL_CTX)

    def test_map_headframe_well_type(self):
        """Test headframe well type mapping"""
        self.assertEqual(
            self.mapper.aind_headpost_type, HeadPostType.MESOSCOPE
        )

    def test_map_headframe_during(self):
        """Test headframe during (initial/followup) mapping"""
        self.assertEqual(self.mapper.aind_headpost_perform_dur, During.INITIAL)

    def test_has_hp_procedure(self):
        """Test detection of headpost procedure"""
        self.assertTrue(self.mapper.has_hp_procedure())

    def test_map_headframe_procedure(self):
        """Test creation of Headframe procedure"""
        surgeries = self.mapper.get_surgeries()

        # Find surgery with headframe
        headframe_surgery = next(
            (
                s
                for s in surgeries
                if any(isinstance(p, Headframe) for p in s.procedures)
            ),
            None,
        )

        self.assertIsNotNone(headframe_surgery)
        headframe = next(
            p for p in headframe_surgery.procedures if isinstance(p, Headframe)
        )
        self.assertEqual(headframe.object_type, "Headframe")
        self.assertEqual(headframe.headframe_type, "Visual Ctx")
        self.assertEqual(headframe.well_type, "Mesoscope")

    def test_map_different_headframe_types(self):
        """Test various headframe type mappings"""
        test_cases = [
            ("Frontal Ctx", HeadPost.FRONTAL_CTX),
            ("Motor Ctx", HeadPost.MOTOR_CTX),
            ("WHC NP", HeadPost.WHC_NP),
            ("WHC 2P", HeadPost.WHC_2P),
        ]

        for headpost_value, expected_enum in test_cases:
            with self.subTest(headpost=headpost_value):
                test_data = deepcopy(self.headframe_data)
                test_data["Headpost"] = headpost_value

                nsb_model = NSB2023List.model_validate(test_data)
                mapper = MappedNSBList(nsb=nsb_model)

                self.assertEqual(mapper.aind_headpost, expected_enum)

    def test_get_surgeries_headframe_validation_error(self):
        """Test headframe procedure with ValidationError fallback"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 15,
            "Date_x0020_of_x0020_Surgery": "2022-01-03T08:00:00Z",
            "Headpost": None,
            "HeadpostType": None,
            "Headpost_x0020_Perform_x0020_Dur": "Follow up Surgery",
            "Procedure": "HP Only",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "Test1LookupId": 2846,
            "SurgeryStatus": "Ready for Feedback",
        }
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)
        surgeries = mapper.get_surgeries()

        self.assertGreater(len(surgeries), 0)
        surgery = surgeries[0]
        headframe = next(
            (p for p in surgery.procedures if isinstance(p, Headframe)), None
        )
        self.assertIsNotNone(headframe)

    def test_get_surgeries_headframe_in_other_procedures(self):
        """Test headframe without during info goes to other_procedures"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 22,
            "Headpost": "Visual Ctx",
            "HeadpostType": "Mesoscope",
            "Procedure": "HP Only",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "Breg2Lamb": 4.5,
            "SurgeryStatus": "Ready for Feedback",
        }
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)
        surgeries = mapper.get_surgeries()

        self.assertGreater(len(surgeries), 0)
        # Should have a surgery with no start date (other_procedures)
        other_surgery = next(
            (s for s in surgeries if s.start_date is None), None
        )
        self.assertIsNotNone(other_surgery)
        self.assertEqual(other_surgery.experimenters[0], "NSB")

    def test_map_custom_headframe_procedure(self):
        """Test mapping of custom procedure with headframe info filled"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 25,
            "Headpost": "Visual Ctx",
            "HeadpostType": "Mesoscope",
            "Procedure": "Custom",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "Breg2Lamb": 4.5,
            "SurgeryStatus": "Ready for Feedback",
        }
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)
        surgeries = mapper.get_surgeries()

        self.assertGreater(len(surgeries), 0)
        surgery = surgeries[0]
        headframe = next(
            (p for p in surgery.procedures if isinstance(p, Headframe)), None
        )
        self.assertIsNotNone(headframe)
        self.assertEqual(headframe.headframe_type, "Visual Ctx")
        self.assertEqual(headframe.well_type, "Mesoscope")


class TestNSB2023CraniotomyMapping(TestCase):
    """Tests craniotomy procedure mapping"""

    @classmethod
    def setUpClass(cls):
        """Create test data once for all tests"""
        cls.craniotomy_data_5mm = {
            "FileSystemObjectType": 0,
            "Id": 3,
            "CraniotomyType": "5mm",
            "Craniotomy_x0020_Perform_x0020_D": "Initial Surgery",
            "Procedure": "Sx-01 Visual Ctx 2P",
            "Headpost": "Visual Ctx",
            "HeadpostType": "Mesoscope",
            "Date_x0020_of_x0020_Surgery": "2022-01-03",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "SurgeryStatus": "Ready for Feedback",
        }
        cls.craniotomy_data_3mm = {
            "FileSystemObjectType": 0,
            "Id": 4,
            "CraniotomyType": "3mm",
            "Craniotomy_x0020_Perform_x0020_D": "Initial Surgery",
            "Procedure": "Sx-01 Visual Ctx 2P",
            "Date_x0020_of_x0020_Surgery": "2022-01-03",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "SurgeryStatus": "Ready for Feedback",
        }
        cls.nsb_model_5mm = NSB2023List.model_validate(cls.craniotomy_data_5mm)
        cls.mapper_5mm = MappedNSBList(nsb=cls.nsb_model_5mm)
        cls.nsb_model_3mm = NSB2023List.model_validate(cls.craniotomy_data_3mm)
        cls.mapper_3mm = MappedNSBList(nsb=cls.nsb_model_3mm)

    def test_map_craniotomy_type_5mm_and_3mm(self):
        """Test 5mm and 3mm craniotomy type mapping"""
        self.assertEqual(
            self.mapper_5mm.aind_craniotomy_type, CraniotomyType.CIRCLE
        )
        self.assertEqual(
            self.mapper_3mm.aind_craniotomy_type, CraniotomyType.CIRCLE
        )

    def test_map_craniotomy_type_variants(self):
        """Test WHC and DHC craniotomy type mappings"""
        test_cases = {
            "WHC 2P": CraniotomyType.WHC,
            "WHC NP": CraniotomyType.WHC,
            "DHC": CraniotomyType.DHC,
        }

        for cran_type, expected_type in test_cases.items():
            with self.subTest(craniotomy_type=cran_type):
                test_data = deepcopy(self.craniotomy_data_5mm)
                test_data["CraniotomyType"] = cran_type

                nsb_model = NSB2023List.model_validate(test_data)
                mapper = MappedNSBList(nsb=nsb_model)

                self.assertEqual(mapper.aind_craniotomy_type, expected_type)

    def test_map_craniotomy_type_none_cases(self):
        """Test None craniotomy type for missing or invalid values"""
        # Test with missing field
        test_data_missing = deepcopy(self.craniotomy_data_5mm)
        test_data_missing["CraniotomyType"] = None
        nsb_model_missing = NSB2023List.model_validate(test_data_missing)
        mapper_missing = MappedNSBList(nsb=nsb_model_missing)
        self.assertIsNone(mapper_missing.aind_craniotomy_type)

        # Test with "Select..." value
        test_data_select = deepcopy(self.craniotomy_data_5mm)
        test_data_select["CraniotomyType"] = "Select..."
        nsb_model_select = NSB2023List.model_validate(test_data_select)
        mapper_select = MappedNSBList(nsb=nsb_model_select)
        self.assertIsNone(mapper_select.aind_craniotomy_type)

    def test_map_craniotomy_size_circle_types(self):
        """Test craniotomy size mapping for 5mm and 3mm"""
        self.assertEqual(self.mapper_5mm.aind_craniotomy_size, 5.0)
        self.assertEqual(self.mapper_3mm.aind_craniotomy_size, 3.0)

    def test_map_craniotomy_size_none_cases(self):
        """Test None size for WHC, DHC, and missing types"""
        test_cases = ["WHC 2P", "DHC", None]

        for cran_type in test_cases:
            with self.subTest(craniotomy_type=cran_type):
                test_data = deepcopy(self.craniotomy_data_5mm)
                if cran_type is None:
                    test_data["CraniotomyType"] = None
                else:
                    test_data["CraniotomyType"] = cran_type

                nsb_model = NSB2023List.model_validate(test_data)
                mapper = MappedNSBList(nsb=nsb_model)

                self.assertIsNone(mapper.aind_craniotomy_size)

    def test_map_craniotomy_coordinates_5mm_only(self):
        """Test craniotomy coordinate system only exists for 5mm"""
        # 5mm has coordinates
        coord_sys_5mm = self.mapper_5mm.aind_craniotomy_coordinates_reference
        self.assertIsNotNone(coord_sys_5mm)
        self.assertEqual(coord_sys_5mm.name, "LAMBDA_ARI")
        self.assertEqual(coord_sys_5mm.origin, Origin.LAMBDA)

        # 3mm returns None
        self.assertIsNone(
            self.mapper_3mm.aind_craniotomy_coordinates_reference
        )

    def test_map_craniotomy_coordinates_none_for_other_types(self):
        """Test None coordinates for non-5mm craniotomy types"""
        test_data = deepcopy(self.craniotomy_data_5mm)
        test_data["CraniotomyType"] = "WHC 2P"

        nsb_model = NSB2023List.model_validate(test_data)
        mapper = MappedNSBList(nsb=nsb_model)

        self.assertIsNone(mapper.aind_craniotomy_coordinates_reference)

    def test_map_craniotomy_position_5mm_only(self):
        """Test craniotomy position only exists for 5mm"""
        # 5mm has position
        position_5mm = self.mapper_5mm.aind_craniotomy_coordinates
        self.assertIsNotNone(position_5mm)
        self.assertIsInstance(position_5mm, Translation)
        self.assertEqual(position_5mm.translation, [1.3, -2.8, 0])

        # 3mm returns None
        self.assertIsNone(self.mapper_3mm.aind_craniotomy_coordinates)

    def test_map_craniotomy_position_none_for_other_types(self):
        """Test None position for non-5mm craniotomy types"""
        test_data = deepcopy(self.craniotomy_data_5mm)
        test_data["CraniotomyType"] = "WHC NP"

        nsb_model = NSB2023List.model_validate(test_data)
        mapper = MappedNSBList(nsb=nsb_model)

        self.assertIsNone(mapper.aind_craniotomy_coordinates)

    def test_map_craniotomy_during(self):
        """Test craniotomy during mapping for initial, follow-up, and None"""
        # Initial (using class mapper)
        self.assertEqual(
            self.mapper_5mm.aind_craniotomy_perform_d, During.INITIAL
        )

        # Follow-up
        test_data_followup = deepcopy(self.craniotomy_data_5mm)
        test_data_followup["Craniotomy_x0020_Perform_x0020_D"] = (
            "Follow up Surgery"
        )
        nsb_model_followup = NSB2023List.model_validate(test_data_followup)
        mapper_followup = MappedNSBList(nsb=nsb_model_followup)
        self.assertEqual(
            mapper_followup.aind_craniotomy_perform_d, During.FOLLOW_UP
        )

        test_data_none = deepcopy(self.craniotomy_data_5mm)
        test_data_none["Craniotomy_x0020_Perform_x0020_D"] = None
        nsb_model_none = NSB2023List.model_validate(test_data_none)
        mapper_none = MappedNSBList(nsb=nsb_model_none)
        self.assertIsNone(mapper_none.aind_craniotomy_perform_d)

    def test_has_cran_procedure(self):
        """Test detection of craniotomy procedure"""
        self.assertTrue(self.mapper_5mm.has_cran_procedure())

        test_data_no_cran = deepcopy(self.craniotomy_data_5mm)
        test_data_no_cran["Procedure"] = "HP Only"
        nsb_model_no_cran = NSB2023List.model_validate(test_data_no_cran)
        mapper_no_cran = MappedNSBList(nsb=nsb_model_no_cran)
        self.assertFalse(mapper_no_cran.has_cran_procedure())

    def test_map_craniotomy_procedure_integration(self):
        """Test creation of complete Craniotomy procedure in Surgery"""
        surgeries = self.mapper_5mm.get_surgeries()

        craniotomy_surgery = next(
            (
                s
                for s in surgeries
                if any(isinstance(p, Craniotomy) for p in s.procedures)
            ),
            None,
        )

        self.assertIsNotNone(craniotomy_surgery)
        craniotomy = next(
            p
            for p in craniotomy_surgery.procedures
            if isinstance(p, Craniotomy)
        )
        self.assertEqual(craniotomy.craniotomy_type, CraniotomyType.CIRCLE)
        self.assertEqual(craniotomy.size, 5.0)

    def test_get_surgeries_craniotomy_validation_error(self):
        """Test craniotomy procedure with ValidationError fallback"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 16,
            "Date_x0020_of_x0020_Surgery": "2022-01-03T08:00:00Z",
            "CraniotomyType": "5mm",
            "Craniotomy_x0020_Perform_x0020_D": "Follow up Surgery",
            "Procedure": "Visual Ctx 2P",
            "Headpost": "Visual Ctx",
            "HeadpostType": "Mesoscope",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "Test1LookupId": 2846,
            "SurgeryStatus": "Ready for Feedback",
        }
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)
        surgeries = mapper.get_surgeries()

        self.assertGreater(len(surgeries), 0)
        surgery = surgeries[0]
        craniotomy = next(
            (p for p in surgery.procedures if isinstance(p, Craniotomy)), None
        )
        self.assertIsNotNone(craniotomy)

    def test_get_surgeries_craniotomy_lambda_ari_coordinate_system(self):
        """Test LAMBDA_ARI coordinate system creation for 5mm craniotomy"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 30,
            "Date_x0020_of_x0020_Surgery": "2022-01-03T08:00:00Z",
            "CraniotomyType": "5mm",
            "Craniotomy_x0020_Perform_x0020_D": "Initial Surgery",
            "Procedure": "Visual Ctx 2P",
            "Headpost": "Visual Ctx",
            "HeadpostType": "Mesoscope",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "Test1LookupId": 2846,
            "Breg2Lamb": 4.5,
            "SurgeryStatus": "Ready for Feedback",
        }
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)
        surgeries = mapper.get_surgeries()

        self.assertGreater(len(surgeries), 0)
        surgery = surgeries[0]
        self.assertIsNotNone(surgery.global_coordinate_system)
        self.assertEqual(surgery.global_coordinate_system.name, "LAMBDA_ARI")
        self.assertIsNotNone(surgery.measured_coordinates)
        self.assertIn(Origin.BREGMA, surgery.measured_coordinates)

    def test_get_surgeries_craniotomy_in_other_procedures(self):
        """Test craniotomy without during info goes to other_procedures"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 31,
            "CraniotomyType": "5mm",
            "Procedure": "Visual Ctx 2P",
            "Headpost": "Visual Ctx",
            "HeadpostType": "Mesoscope",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "Breg2Lamb": 4.5,
            "SurgeryStatus": "Ready for Feedback",
        }
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)
        surgeries = mapper.get_surgeries()

        self.assertGreater(len(surgeries), 0)
        other_surgery = next(
            (s for s in surgeries if s.start_date is None), None
        )
        self.assertIsNotNone(other_surgery)
        self.assertEqual(other_surgery.experimenters[0], "NSB")
        craniotomy = next(
            (p for p in other_surgery.procedures if isinstance(p, Craniotomy)),
            None,
        )
        self.assertIsNotNone(craniotomy)

    def test_map_custom_craniotomy_procedure(self):
        """Test mapping of custom procedure with craniotomy info filled"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 32,
            "CraniotomyType": "5mm",
            "Procedure": "Custom",
            "Headpost": "Visual Ctx",
            "HeadpostType": "Mesoscope",
            "Date_x0020_of_x0020_Surgery": "2022-01-03",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "Breg2Lamb": 4.5,
            "SurgeryStatus": "Ready for Feedback",
        }
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)
        surgeries = mapper.get_surgeries()

        self.assertGreater(len(surgeries), 0)
        surgery = surgeries[0]
        craniotomy = next(
            (p for p in surgery.procedures if isinstance(p, Craniotomy)), None
        )
        self.assertIsNotNone(craniotomy)
        self.assertEqual(craniotomy.craniotomy_type, CraniotomyType.CIRCLE)
        self.assertEqual(craniotomy.size, 5.0)


class TestNSB2023InjectionMapping(TestCase):
    """Tests brain injection procedure mapping"""

    @classmethod
    def setUpClass(cls):
        """Create test data once for all tests"""
        cls.injection_data = {
            "FileSystemObjectType": 0,
            "Id": 4,
            "Burr_x0020_hole_x0020_2": "Injection",
            "ML2ndInj": 3.0,
            "AP2ndInj": -2.45,
            "DV2ndInj": 3.1,
            "Hemisphere2ndInj": "Right",
            "Inj2Type": "Nanoject (Pressure)",
            "inj2volperdepth": 500.2,
            "Burr2_x0020_Perform_x0020_During": "Initial Surgery",
            "Inj2Angle_v2": 10.0,
            "Date_x0020_of_x0020_Surgery": "2022-01-03",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "Burr_x0020_2_x0020_Intended_x002": [
                "FRP - Frontal pole cerebral cortex"
            ],
            "SurgeryStatus": "Ready for Feedback",
        }
        cls.nsb_model = NSB2023List.model_validate(cls.injection_data)
        cls.mapper = MappedNSBList(nsb=cls.nsb_model)

    def test_map_burr_hole_procedure_type(self):
        """Test burr hole procedure type mapping"""
        self.assertEqual(
            self.mapper.aind_burr_hole_2, BurrHoleProcedure.INJECTION
        )

    def test_map_injection_coordinates(self):
        """Test injection coordinate mapping"""
        self.assertEqual(self.mapper.aind_ml2nd_inj, Decimal("3.0"))
        self.assertEqual(self.mapper.aind_ap2nd_inj, Decimal("-2.45"))
        self.assertEqual(self.mapper.aind_dv2nd_inj, Decimal("3.1"))

    def test_map_injection_type_nanoject(self):
        """Test Nanoject injection type mapping"""
        self.assertEqual(self.mapper.aind_inj2_type, InjectionType.NANOJECT)

    def test_map_injection_volume(self):
        """Test injection volume mapping"""
        self.assertEqual(self.mapper.aind_inj2volperdepth, 500.2)

    def test_map_injection_hemisphere(self):
        """Test injection hemisphere mapping"""
        hemisphere = self.mapper.aind_hemisphere2nd_inj
        self.assertIsNotNone(hemisphere)
        self.assertEqual(hemisphere.value, "Right")

    def test_injection_side_and_rotation(self):
        """Use the recorded side first, then signed ML, then the raw angle."""
        for recorded, ml, angle, side, expected in (
            ("Left", 3.0, 10, AnatomicalRelative.LEFT, -10),
            ("Right", -3.0, -10, AnatomicalRelative.RIGHT, 10),
            ("Right", 0.0, -10, AnatomicalRelative.RIGHT, 10),
            ("Left", None, 10, AnatomicalRelative.LEFT, -10),
            ("Select...", -3.0, 10, AnatomicalRelative.LEFT, -10),
            (None, 3.0, -10, AnatomicalRelative.RIGHT, 10),
            (None, 0.0, -10, None, -10),
            (None, None, 10, None, 10),
        ):
            with self.subTest(recorded=recorded, ml=ml, angle=angle):
                data = dict(
                    self.injection_data,
                    Hemisphere2ndInj=recorded,
                    ML2ndInj=ml,
                    Inj2Angle_v2=angle,
                )
                mapper = MappedNSBList(nsb=NSB2023List.model_validate(data))
                info = mapper.burr_hole_info(2)
                self.assertEqual(info.hemisphere, side)
                injection = next(
                    p
                    for p in mapper.get_surgeries()[0].procedures
                    if isinstance(p, BrainInjection)
                )
                self.assertEqual(
                    injection.coordinates[0][1].angles, [expected, 0, 0]
                )

    def test_map_burr_hole_info(self):
        """Test burr hole info compilation"""
        burr_info = self.mapper.burr_hole_info(2)
        self.assertIsNotNone(burr_info)
        self.assertEqual(burr_info.coordinate_ml, Decimal("3.0"))
        self.assertEqual(burr_info.coordinate_ap, Decimal("-2.45"))
        self.assertIsInstance(
            burr_info.targeted_structure[0], BrainStructureModel
        )
        self.assertEqual(
            burr_info.targeted_structure[0].name,
            "Frontal pole, cerebral cortex",
        )
        self.assertIn(Decimal("3.1"), burr_info.coordinate_depth)

    def test_map_burr_hole_during(self):
        """Test burr hole during mapping"""
        self.assertEqual(self.mapper.aind_burr2_perform_during, During.INITIAL)

    def test_map_iontophoresis_injection(self):
        """Test iontophoresis injection type"""
        test_data = deepcopy(self.injection_data)
        test_data["Inj2Type"] = "Iontophoresis"
        test_data["Inj2Current"] = "5 uA"
        test_data["Inj2IontoTime"] = "10 min"

        nsb_model = NSB2023List.model_validate(test_data)
        mapper = MappedNSBList(nsb=nsb_model)

        self.assertEqual(mapper.aind_inj2_type, InjectionType.IONTOPHORESIS)
        self.assertEqual(mapper.aind_inj2_current, 5.0)
        self.assertEqual(mapper.aind_inj2_ionto_time, 10.0)

    def test_map_targeted_structures(self):
        """Test mapping of targeted brain structures for burr holes"""
        test_data = {
            "Burr_x0020_1_x0020_Intended_x002": ["INVALID"],
            "Burr_x0020_2_x0020_Intended_x002": [
                "FRP - Frontal pole cerebral cortex"
            ],
            "Burr_x0020_3_x0020_Intended_x002": [None],
            "Burr_x0020_4_x0020_Intended_x002": ["PL - Prelimbic area"],
            "Burr_x0020_5_x0020_Intended_x002": ["DG - Dentate gyrus"],
            "Burr_x0020_6_x0020_Intended_x002": [
                "CA1 - Field CA1",
                "CA2 - Field CA2",
            ],
        }
        nsb_model = NSB2023List.model_construct(**test_data)
        mapper = MappedNSBList(nsb=nsb_model)
        self.assertEqual(mapper.aind_burr_1_intended, [])
        self.assertEqual(
            mapper.aind_burr_2_intended[0].name,
            "Frontal pole, cerebral cortex",
        )
        self.assertEqual(mapper.aind_burr_3_intended, [])
        self.assertIsNotNone(mapper.aind_burr_4_intended[0])
        self.assertIsNotNone(mapper.aind_burr_5_intended[0])
        self.assertEqual(len(mapper.aind_burr_6_intended), 2)

    def test_burr_hole_info_edge_case(self):
        """Test burr_hole_info returns empty info when no burr hole exists"""
        bh_info = self.mapper.burr_hole_info(0)
        self.assertIsNone(bh_info.hemisphere)

    def test_get_surgeries_injection_validation_error(self):
        """Test iontophoresis injection dynamics with ValidationError"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 200,
            "Date_x0020_of_x0020_Surgery": "2022-01-03T08:00:00Z",
            "Burr_x0020_hole_x0020_1": "Injection",
            "Virus_x0020_M_x002f_L": 2.0,
            "Virus_x0020_A_x002f_P": 3.0,
            "Virus_x0020_D_x002f_V": 4.0,
            "Burr1_x0020_Perform_x0020_During": "Initial Surgery",
            "Inj1Type": "Iontophoresis",
            "Inj1IontoTime": "10 min",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "Test1LookupId": 2846,
            "SurgeryStatus": "Ready for Feedback",
        }
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)
        surgeries = mapper.get_surgeries()

        self.assertGreater(len(surgeries), 0)
        surgery = surgeries[0]
        injection = next(
            (p for p in surgery.procedures if isinstance(p, BrainInjection)),
            None,
        )
        self.assertIsNotNone(injection)
        self.assertIsNotNone(injection.dynamics)
        self.assertEqual(injection.dynamics[0].duration, 10)
        self.assertEqual(injection.dynamics[0].duration_unit, TimeUnit.M)

    def test_get_surgeries_injection_validation_error_nanoject(self):
        """Test nanoject injection dynamics with ValidationError fallback"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 18,
            "Date_x0020_of_x0020_Surgery": "2022-01-03T08:00:00Z",
            "Burr_x0020_hole_x0020_1": "Injection",
            "Virus_x0020_M_x002f_L": 2.0,
            "Virus_x0020_A_x002f_P": 3.0,
            "Virus_x0020_D_x002f_V": 4.0,
            "Burr1_x0020_Perform_x0020_During": "Initial Surgery",
            "Inj1Type": "Nanoject (Pressure)",
            "inj1volperdepth": 500.0,
            "Inj1LenghtofTime": "5 min",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "Test1LookupId": 2846,
            "SurgeryStatus": "Ready for Feedback",
        }
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)
        surgeries = mapper.get_surgeries()

        self.assertGreater(len(surgeries), 0)
        surgery = surgeries[0]
        injection = next(
            (p for p in surgery.procedures if isinstance(p, BrainInjection)),
            None,
        )
        self.assertIsNotNone(injection)
        self.assertIsNotNone(injection.dynamics)
        self.assertIsNone(injection.dynamics[0].duration_unit)

    def test_get_surgeries_injection_dynamics_validation_error(self):
        """Test brain injection with ValidationError fallback"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 19,
            "Date_x0020_of_x0020_Surgery": "2022-01-03T08:00:00Z",
            "Burr_x0020_hole_x0020_1": "Injection",
            "Virus_x0020_M_x002f_L": 2.0,
            "Virus_x0020_A_x002f_P": 3.0,
            "Virus_x0020_D_x002f_V": 4.0,
            "Burr1_x0020_Perform_x0020_During": "Initial Surgery",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "Test1LookupId": 2846,
            "Inj1Type": "Nanoject (Pressure)",
            "SurgeryStatus": "Ready for Feedback",
        }
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)
        surgeries = mapper.get_surgeries()

        self.assertGreater(len(surgeries), 0)
        surgery = surgeries[0]
        injection = next(
            (p for p in surgery.procedures if isinstance(p, BrainInjection)),
            None,
        )
        self.assertIsNotNone(injection)

    def test_get_surgeries_injection_without_coordinate_system(self):
        """Test injection without coordinate system (no during info)"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 26,
            "Burr_x0020_hole_x0020_1": "Injection",
            "Virus_x0020_M_x002f_L": 2.0,
            "Virus_x0020_A_x002f_P": 3.0,
            "Virus_x0020_D_x002f_V": 4.0,
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "SurgeryStatus": "Ready for Feedback",
        }
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)
        surgeries = mapper.get_surgeries()

        self.assertGreater(len(surgeries), 0)
        surgery = surgeries[0]
        injection = next(
            (p for p in surgery.procedures if isinstance(p, BrainInjection)),
            None,
        )
        self.assertIsNotNone(injection)

    def test_burr_hole_info_invalid_number(self):
        """Test burr_hole_info with invalid burr hole number"""
        burr_info_0 = self.mapper.burr_hole_info(0)
        burr_info_7 = self.mapper.burr_hole_info(7)
        burr_info_negative = self.mapper.burr_hole_info(-1)
        burr_info_large = self.mapper.burr_hole_info(100)

        for burr_info in [
            burr_info_0,
            burr_info_7,
            burr_info_negative,
            burr_info_large,
        ]:
            self.assertIsInstance(burr_info, BurrHoleInfo)
            self.assertIsNone(burr_info.hemisphere)
            self.assertIsNone(burr_info.coordinate_ml)
            self.assertIsNone(burr_info.coordinate_ap)
            self.assertIsNone(burr_info.coordinate_depth)
            self.assertIsNone(burr_info.during)

    def test_map_burr_hole_info_with_minimal_data(self):
        """Test burr_hole_info with minimal required data"""
        minimal_data = {
            "FileSystemObjectType": 0,
            "Id": 1,
        }
        nsb_model = NSB2023List.model_validate(minimal_data)
        mapper = MappedNSBList(nsb=nsb_model)

        for i in range(1, 7):
            burr_info = mapper.burr_hole_info(i)
            self.assertIsInstance(burr_info, BurrHoleInfo)

    def test_map_burr_hole_injection_materials_nonviral(self):
        """Test mapping of non-viral materials with concentration"""
        nonviral_materials = [
            InjectableMaterial(material="Muscimol", titer_str="0.5 mg/ml"),
            InjectableMaterial(material="Saline", titer_str="2.5 mg/mL"),
        ]

        nsb_data = {"FileSystemObjectType": 0, "Id": 1}
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)

        injection_materials = mapper.map_burr_hole_injection_materials(
            nonviral_materials
        )

        self.assertEqual(len(injection_materials), 2)
        self.assertIsInstance(injection_materials[0], NonViralMaterial)
        self.assertEqual(injection_materials[0].name, "Muscimol")
        self.assertEqual(injection_materials[0].concentration, Decimal("0.5"))
        self.assertEqual(injection_materials[0].source, Organization.UNKNOWN)
        self.assertEqual(injection_materials[0].concentration_unit, "mg/mL")

        self.assertIsInstance(injection_materials[1], NonViralMaterial)
        self.assertEqual(injection_materials[1].name, "Saline")
        self.assertEqual(injection_materials[1].concentration, Decimal("2.5"))

    def test_map_burr_hole_injection_materials_missing_titer(self):
        """Test materials without a valid titer are kept, placeholders not"""
        materials = [
            InjectableMaterial(material="221118-11"),
            InjectableMaterial(material="VT6181g", titer_str="N/A"),
            InjectableMaterial(material="xxx", titer_str="xxx"),
            InjectableMaterial(material="placeholder ", titer_str="0"),
            InjectableMaterial(material="ACSF", titer_str="ACSF"),
            InjectableMaterial(material=None, titer_str="1.0E+12"),
        ]

        nsb_model = NSB2023List.model_validate(
            {"FileSystemObjectType": 0, "Id": 1}
        )
        mapper = MappedNSBList(nsb=nsb_model)

        injection_materials = mapper.map_burr_hole_injection_materials(
            materials
        )

        self.assertEqual(
            [m.name for m in injection_materials], ["221118-11", "VT6181g"]
        )
        self.assertTrue(
            all(isinstance(m, ViralMaterial) for m in injection_materials)
        )
        self.assertIsNone(injection_materials[0].titer)

    def test_map_burr_hole_info_with_partial_coordinates(self):
        """Test burr_hole_info when some coordinates are missing"""
        test_data = {
            "FileSystemObjectType": 0,
            "Id": 1,
            "ML2ndInj": 2.0,
            "DV2ndInj": 1.5,
        }
        nsb_model = NSB2023List.model_validate(test_data)
        mapper = MappedNSBList(nsb=nsb_model)

        burr_info = mapper.burr_hole_info(2)
        self.assertEqual(burr_info.coordinate_ml, 2.0)
        self.assertIsNone(burr_info.coordinate_ap)
        self.assertIsNotNone(burr_info.coordinate_depth)

    def test_get_surgeries_injection_dynamics_iontophoresis_model_construct(
        self,
    ):
        """Test iontophoresis dynamics falls back to model_construct"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 102,
            "Date_x0020_of_x0020_Surgery": "2022-01-03T08:00:00Z",
            "Burr_x0020_hole_x0020_1": "Injection",
            "Virus_x0020_M_x002f_L": 2.0,
            "Virus_x0020_A_x002f_P": 3.0,
            "Virus_x0020_D_x002f_V": 4.0,
            "Burr1_x0020_Perform_x0020_During": "Initial Surgery",
            "Inj1Type": "Iontophoresis",
            "Inj1Current": "5 uA",
            "Inj1IontoTime": "10 min",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "Test1LookupId": 2846,
            "SurgeryStatus": "Ready for Feedback",
        }
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)

        surgeries = mapper.get_surgeries()
        self.assertGreater(len(surgeries), 0)

        surgery = surgeries[0]
        injection = next(
            (p for p in surgery.procedures if isinstance(p, BrainInjection)),
            None,
        )
        self.assertIsNotNone(injection)
        self.assertIsNotNone(injection.dynamics)
        self.assertGreater(len(injection.dynamics), 0)
        self.assertEqual(injection.dynamics[0].duration_unit, TimeUnit.M)


class TestNSB2023FiberImplantMapping(TestCase):
    """Tests fiber implant/probe implant mapping"""

    @classmethod
    def setUpClass(cls):
        """Create test data once for all tests"""
        cls.fiber_data = {
            "FileSystemObjectType": 0,
            "Id": 5,
            "Burr_x0020_hole_x0020_1": "Fiber Implant",
            "FiberImplant2DV": -2.0,
            "Fiber_x0020_Implant2_x0020_Lengt": "4.5 mm",
            "Burr_x0020_2_x0020_Fiber_x0020_T": "Standard (Provided by NSB)",
            "Burr1_x0020_Perform_x0020_During": "Initial Surgery",
            "Date_x0020_of_x0020_Surgery": "2022-01-03",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "SurgeryStatus": "Ready for Feedback",
        }
        cls.nsb_model = NSB2023List.model_validate(cls.fiber_data)
        cls.mapper = MappedNSBList(nsb=cls.nsb_model)

    def test_map_fiber_implant_procedure_type(self):
        """Test fiber implant procedure type detection"""
        self.assertEqual(
            self.mapper.aind_burr_hole_1, BurrHoleProcedure.FIBER_IMPLANT
        )

    def test_map_fiber_implant_depth(self):
        """Test fiber implant depth mapping"""
        self.assertEqual(self.mapper.aind_fiber_implant2_dv, -2.0)

    def test_map_fiber_implant_length(self):
        """Test fiber implant length mapping"""
        self.assertEqual(self.mapper.aind_fiber_implant2_lengt, 4.5)

    def test_map_fiber_type_standard(self):
        """Test standard fiber type mapping"""
        self.assertEqual(self.mapper.aind_burr_2_fiber_t, FiberType.STANDARD)

    def test_map_fiber_type_custom(self):
        """Test custom fiber type mapping"""
        test_data = deepcopy(self.fiber_data)
        test_data["Burr_x0020_2_x0020_Fiber_x0020_T"] = "Custom"
        test_data["LongRequestorComments"] = "Custom fiber details"

        nsb_model = NSB2023List.model_validate(test_data)
        mapper = MappedNSBList(nsb=nsb_model)
        burr_fiber_probe = mapper._map_burr_fiber_probe(
            burr_info=mapper.burr_hole_info(2)
        )

        self.assertEqual(mapper.aind_burr_2_fiber_t, FiberType.CUSTOM)
        self.assertEqual(
            mapper.aind_long_requestor_comments, "Custom fiber details"
        )
        self.assertIsNotNone(burr_fiber_probe.notes)

    def test_get_surgeries_fiber_implant_with_multiple_targets(self):
        """Test fiber implant with multiple targeted structures"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 25,
            "Date_x0020_of_x0020_Surgery": "2022-01-03T08:00:00Z",
            "Burr_x0020_hole_x0020_1": "Fiber Implant",
            "Virus_x0020_M_x002f_L": 2.0,
            "Virus_x0020_A_x002f_P": 3.0,
            "Virus_x0020_D_x002f_V": 4.0,
            "Burr1_x0020_Perform_x0020_During": "Initial Surgery",
            "Burr_x0020_1_x0020_Intended_x002": [
                "FRP - Frontal pole cerebral cortex",
                "PL - Prelimbic area",
            ],
            "Burr_x0020_1_x0020_Fiber_x0020_T": "Standard (Provided by NSB)",
            "Fiber_x0020_Implant1_x0020_Lengt": "2.0 mm",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "Test1LookupId": 2846,
            "SurgeryStatus": "Ready for Feedback",
        }
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)
        with (
            pytest.warns(UserWarning, match="Pydantic serializer warnings"),
        ):
            surgeries = mapper.get_surgeries()

            self.assertGreater(len(surgeries), 0)
            surgery = surgeries[0]
            probe_implant = next(
                (p for p in surgery.procedures if isinstance(p, ProbeImplant)),
                None,
            )
            self.assertIsNotNone(probe_implant)
            self.assertIsNotNone(
                probe_implant.device_config.primary_targeted_structure
            )
            self.assertEqual(
                len(probe_implant.device_config.other_targeted_structure), 1
            )

    def test_get_surgeries_fiber_probe_name_assignment(self):
        """Test fiber probe name assignment in full surgery workflow"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 14,
            "Date_x0020_of_x0020_Surgery": "2022-03-15T08:00:00Z",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "Test1LookupId": 2846,
            "Burr_x0020_hole_x0020_1": "Fiber Implant",
            "Virus_x0020_M_x002f_L": 2.0,
            "Virus_x0020_A_x002f_P": 3.0,
            "Virus_x0020_D_x002f_V": 4.0,
            "Burr1_x0020_Perform_x0020_During": "Initial Surgery",
            "Burr_x0020_1_x0020_Fiber_x0020_T": "Standard (Provided by NSB)",
            "Fiber_x0020_Implant1_x0020_Lengt": "2.0 mm",
            "Burr_x0020_hole_x0020_2": "Fiber Implant",
            "ML2ndInj": 1.5,
            "AP2ndInj": 3.0,
            "DV2ndInj": 3.5,
            "Burr2_x0020_Perform_x0020_During": "Initial Surgery",
            "Burr_x0020_2_x0020_Fiber_x0020_T": "Standard (Provided by NSB)",
            "Fiber_x0020_Implant2_x0020_Lengt": "5.0 mm",
            "Iso_x0020_On": 1.5,
            "HPIsoLevel": 1.8,
            "SurgeryStatus": "Ready for Feedback",
        }
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)
        with (
            pytest.warns(UserWarning, match="Pydantic serializer warnings"),
        ):
            surgeries = mapper.get_surgeries()

            self.assertGreater(len(surgeries), 0)
            surgery = surgeries[0]
            fiber_count = sum(
                1
                for proc in surgery.procedures
                if isinstance(proc, ProbeImplant)
            )
            self.assertEqual(fiber_count, 2)
            for proc in surgery.procedures:
                if isinstance(proc, ProbeImplant):
                    self.assertIsNotNone(proc.implanted_device.name)
                    self.assertTrue(
                        proc.implanted_device.name.startswith("Fiber_")
                    )

    def test_get_surgeries_fiber_probe_missing_coordinate(self):
        """Test a fiber probe with no AP coordinate doesn't stop mapping"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 15,
            "Date_x0020_of_x0020_Surgery": "2022-03-15T08:00:00Z",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "Burr_x0020_hole_x0020_1": "Fiber Implant",
            "Virus_x0020_M_x002f_L": 2.0,
            "Virus_x0020_A_x002f_P": 3.0,
            "Virus_x0020_D_x002f_V": 4.0,
            "Burr1_x0020_Perform_x0020_During": "Initial Surgery",
            "Burr_x0020_1_x0020_Fiber_x0020_T": "Standard (Provided by NSB)",
            "Fiber_x0020_Implant1_x0020_Lengt": "2.0 mm",
            "Burr_x0020_hole_x0020_2": "Fiber Implant",
            "ML2ndInj": 1.5,
            "DV2ndInj": 3.5,
            "Burr2_x0020_Perform_x0020_During": "Initial Surgery",
            "Burr_x0020_2_x0020_Fiber_x0020_T": "Standard (Provided by NSB)",
            "Fiber_x0020_Implant2_x0020_Lengt": "5.0 mm",
            "SurgeryStatus": "Ready for Feedback",
        }
        mapper = MappedNSBList(nsb=NSB2023List.model_validate(nsb_data))
        with pytest.warns(UserWarning, match="Pydantic serializer warnings"):
            surgeries = mapper.get_surgeries()
        probe_names = [
            proc.implanted_device.name
            for proc in surgeries[0].procedures
            if isinstance(proc, ProbeImplant)
        ]
        self.assertEqual(["Fiber_0", "Fiber_1"], probe_names)

    def test_get_surgeries_fiber_probe_no_coordinates(self):
        """Test a fiber probe with no coordinates still gets a name"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 16,
            "Date_x0020_of_x0020_Surgery": "2022-03-15T08:00:00Z",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "Burr_x0020_hole_x0020_1": "Fiber Implant",
            "Virus_x0020_Hemisphere": "Left",
            "Virus_x0020_M_x002f_L": -0.85,
            "Virus_x0020_A_x002f_P": -5.4,
            "FiberImplant1DV": -2.8,
            "Burr1_x0020_Perform_x0020_During": "Initial Surgery",
            "Burr_x0020_1_x0020_Fiber_x0020_t": "Standard (provided by NSB)",
            "Fiber_x0020_Implant1_x0020_Lengt": "4.5 mm",
            "Burr_x0020_hole_x0020_5": "Fiber Implant",
            "Burr5_x0020_Perform_x0020_During": "Initial Surgery",
            "SurgeryStatus": "Ready for Feedback",
        }
        mapper = MappedNSBList(nsb=NSB2023List.model_validate(nsb_data))
        with pytest.warns(UserWarning, match="Pydantic serializer warnings"):
            surgeries = mapper.get_surgeries()
        probes = [
            proc
            for proc in surgeries[0].procedures
            if isinstance(proc, ProbeImplant)
        ]
        self.assertEqual(
            ["Fiber_0", "Fiber_1"],
            [p.implanted_device.name for p in probes],
        )
        self.assertEqual(
            ["Fiber_0", "Fiber_1"],
            [p.device_config.device_name for p in probes],
        )

    def test_get_surgeries_fiber_implant_in_other_procedures(self):
        """Test fiber implant without during info goes to other_procedures"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 105,
            "Burr_x0020_hole_x0020_1": "Fiber Implant",
            "Virus_x0020_M_x002f_L": 2.0,
            "Virus_x0020_A_x002f_P": 3.0,
            "Virus_x0020_D_x002f_V": 4.0,
            "Burr_x0020_1_x0020_Fiber_x0020_T": "Standard (Provided by NSB)",
            "Fiber_x0020_Implant1_x0020_Lengt": "2.0 mm",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "SurgeryStatus": "Ready for Feedback",
        }
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)

        surgeries = mapper.get_surgeries()
        self.assertGreater(len(surgeries), 0)
        other_surgery = next(
            (s for s in surgeries if s.start_date is None), None
        )
        self.assertIsNotNone(other_surgery)
        probe_implant = next(
            (
                p
                for p in other_surgery.procedures
                if isinstance(p, ProbeImplant)
            ),
            None,
        )
        self.assertIsNotNone(probe_implant)

    def test_fiber_probe_coordinate_system_properties(self):
        """Test fiber probe coordinate system has correct properties"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 106,
            "Date_x0020_of_x0020_Surgery": "2022-03-15T08:00:00Z",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "Test1LookupId": 2846,
            "Burr_x0020_hole_x0020_1": "Fiber Implant",
            "Virus_x0020_M_x002f_L": 2.0,
            "Virus_x0020_A_x002f_P": 3.0,
            "Virus_x0020_D_x002f_V": 4.0,
            "Burr1_x0020_Perform_x0020_During": "Initial Surgery",
            "Burr_x0020_1_x0020_Fiber_x0020_T": "Standard (Provided by NSB)",
            "Fiber_x0020_Implant1_x0020_Lengt": "2.0 mm",
            "FiberImplant1DV": 3.8,
            "Iso_x0020_On": 1.5,
            "HPIsoLevel": 1.8,
            "SurgeryStatus": "Ready for Feedback",
        }
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)
        with (
            pytest.warns(UserWarning, match="Pydantic serializer warnings"),
        ):
            surgeries = mapper.get_surgeries()

            self.assertGreater(len(surgeries), 0)
            surgery = surgeries[0]
            probe_implant = next(
                (p for p in surgery.procedures if isinstance(p, ProbeImplant)),
                None,
            )
            self.assertIsNotNone(probe_implant)
            coord_sys = probe_implant.device_config.local_coordinate_system
            self.assertIsNotNone(coord_sys)
            self.assertEqual(coord_sys, FIBER_PROBE_RSA)
            self.assertEqual(coord_sys.origin, Origin.TIP)
            self.assertEqual(coord_sys.axis_unit, SizeUnit.MM)
            self.assertEqual(
                [axis.name for axis in coord_sys.axes],
                [AxisName.X, AxisName.Y, AxisName.Z],
            )
            self.assertEqual(coord_sys.axes[1].direction, Direction.IS)
            self.assertIsNotNone(probe_implant.device_config.transform)
            transform = probe_implant.device_config.transform
            # No angle in the source data, so no Rotation: the entry point,
            # then the fiber depth down the probe's -Y axis
            self.assertEqual(len(transform), 2)
            entry, depth = transform
            self.assertIsInstance(entry, Translation)
            self.assertEqual(len(entry.translation), 3)
            self.assertEqual(entry.translation[2], 0)
            self.assertEqual(
                depth.reference_coordinate_system,
                ReferenceCoordinateSystem.LOCAL,
            )
            self.assertEqual(depth.translation, [0, -3.8, 0])
            self.assertIsNotNone(surgery.global_coordinate_system)
            self.assertEqual(
                surgery.global_coordinate_system.name, "BREGMA_ARI"
            )


class TestNSB2023SpinalInjectionMapping(TestCase):
    """Tests spinal injection procedure mapping"""

    def test_map_spinal_location_c1_c2(self):
        """Test spinal location mapping for C1-C2"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 6,
            "Burr_x0020_1_x0020_Spinal_x0020_": "Between C1-C2",
        }
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)

        self.assertEqual(
            mapper.aind_burr_1_spinal_location, Origin.BETWEEN_C1_C2
        )

    def test_map_spinal_coordinate_system_name(self):
        """Test spinal coordinate system name generation"""
        c1c2_name = MappedNSBList._get_spinal_coordinate_system_name(
            Origin.BETWEEN_C1_C2
        )
        self.assertEqual(c1c2_name, "C1C2_ARD")

        none_name = MappedNSBList._get_spinal_coordinate_system_name(None)
        self.assertEqual(none_name, "Spinal_ARD")

        tip_name = MappedNSBList._get_spinal_coordinate_system_name(Origin.TIP)
        self.assertEqual(tip_name, "Spinal_ARD")

    def test_map_various_spinal_locations(self):
        """Test different spinal location mappings"""
        test_cases = [
            ("Between C2-C3", Origin.BETWEEN_C2_C3, "C2C3_ARD"),
            ("Between C3-C4", Origin.BETWEEN_C3_C4, "C3C4_ARD"),
            ("Between T1-T2", Origin.BETWEEN_T1_T2, "T1T2_ARD"),
        ]

        for location_str, expected_origin, expected_coord_name in test_cases:
            with self.subTest(location=location_str):
                nsb_data = {
                    "FileSystemObjectType": 0,
                    "Id": 1,
                    "Burr_x0020_1_x0020_Spinal_x0020_": location_str,
                }
                nsb_model = NSB2023List.model_validate(nsb_data)
                mapper = MappedNSBList(nsb=nsb_model)

                self.assertEqual(
                    mapper.aind_burr_1_spinal_location, expected_origin
                )
                coord_name = mapper._get_spinal_coordinate_system_name(
                    expected_origin
                )
                self.assertEqual(coord_name, expected_coord_name)

    def test_determine_coordinate_system_spinal_injection(self):
        """Test coordinate system determination with T1-T2 spinal injection"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 3,
            "Burr_x0020_hole_x0020_2": "Spinal Injection",
            "Burr_x0020_2_x0020_Spinal_x0020_": "Between T1-T2",
            "Burr2_x0020_Perform_x0020_During": "Follow up Surgery",
        }
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)

        coord_sys = mapper.determine_surgery_coordinate_system(
            During.FOLLOW_UP
        )
        self.assertIsNotNone(coord_sys)
        self.assertEqual(coord_sys.name, "T1T2_ARD")
        self.assertEqual(coord_sys.origin, Origin.BETWEEN_T1_T2)

    def test_get_surgeries_spinal_injection(self):
        """Test spinal injection procedure in surgery"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 23,
            "Date_x0020_of_x0020_Surgery": "2022-01-03T08:00:00Z",
            "Burr_x0020_hole_x0020_1": "Spinal Injection",
            "Burr_x0020_1_x0020_Spinal_x0020_": "Between C1-C2",
            "Virus_x0020_M_x002f_L": 2.0,
            "Virus_x0020_A_x002f_P": 3.0,
            "Virus_x0020_D_x002f_V": 4.0,
            "Burr1_x0020_Perform_x0020_During": "Initial Surgery",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "Test1LookupId": 2846,
            "SurgeryStatus": "Ready for Feedback",
        }
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)
        surgeries = mapper.get_surgeries()

        self.assertGreater(len(surgeries), 0)
        surgery = surgeries[0]
        self.assertIsNotNone(surgery.global_coordinate_system)
        self.assertTrue(
            surgery.global_coordinate_system.name.startswith("C1C2")
        )


class TestNSB2023SurgeryIntegration(TestCase):
    """Tests complete Surgery object creation"""

    @classmethod
    def setUpClass(cls):
        """Create comprehensive test data"""
        cls.hp_cran_surgery_data = {
            "FileSystemObjectType": 0,
            "Id": 7,
            "Date_x0020_of_x0020_Surgery": "2022-01-03",
            "Weight_x0020_before_x0020_Surger": 25.2,
            "Weight_x0020_after_x0020_Surgery": 28.2,
            "HpWorkStation": "SWS 4",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "Headpost": "Visual Ctx",
            "HeadpostType": "Mesoscope",
            "Headpost_x0020_Perform_x0020_Dur": "Initial Surgery",
            "CraniotomyType": "5mm",
            "Craniotomy_x0020_Perform_x0020_D": "Initial Surgery",
            "Procedure": "Sx-01 Visual Ctx 2P",
            "Test1LookupId": 2846,
            "Breg2Lamb": 4.5,
            "Iso_x0020_On": 1.5,
            "HPIsoLevel": 2.0,
            "HPRecovery": 25,
            "SurgeryStatus": "Ready for Feedback",
        }

        cls.fiber_implant_surgery_data = {
            "FileSystemObjectType": 0,
            "Id": 10,
            "Date_x0020_of_x0020_Surgery": "2022-03-15",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "Test1LookupId": 2846,
            "Burr_x0020_hole_x0020_1": "Fiber Implant",
            "Virus_x0020_M_x002f_L": 2.0,
            "Virus_x0020_A_x002f_P": 3.0,
            "Virus_x0020_D_x002f_V": 4.0,
            "Burr1_x0020_Perform_x0020_During": "Initial Surgery",
            "Burr_x0020_1_x0020_Fiber_x0020_T": "Standard (Provided by NSB)",
            "Fiber_x0020_Implant1_x0020_Lengt": "2.0 mm",
            "Burr_x0020_hole_x0020_2": "Fiber Implant",
            "ML2ndInj": 1.5,
            "AP2ndInj": 3.0,
            "DV2ndInj": 3.5,
            "Burr2_x0020_Perform_x0020_During": "Initial Surgery",
            "Burr_x0020_2_x0020_Fiber_x0020_T": "Standard (Provided by NSB)",
            "Fiber_x0020_Implant2_x0020_Lengt": "5.0 mm",
            "Iso_x0020_On": 1.5,
            "HPIsoLevel": 1.8,
            "HPRecovery": 30,
            "SurgeryStatus": "Ready for Feedback",
        }

        cls.fiber_followup_surgery_data = {
            "FileSystemObjectType": 0,
            "Id": 11,
            "Date_x0020_of_x0020_Surgery": "2022-03-01",
            "Date1stInjection": "2022-03-15",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "Test1LookupId": 2846,
            "test_x0020_1st_x0020_round_x0020_LookupId": 2847,
            "Burr_x0020_hole_x0020_1": "Fiber Implant",
            "Virus_x0020_M_x002f_L": 2.0,
            "Virus_x0020_A_x002f_P": 3.0,
            "Virus_x0020_D_x002f_V": 4.0,
            "Burr1_x0020_Perform_x0020_During": "Follow up Surgery",
            "Burr_x0020_1_x0020_Fiber_x0020_T": "Standard (Provided by NSB)",
            "Fiber_x0020_Implant1_x0020_Lengt": "2.0 mm",
            "FirstInjectionIsoDuration": 1.5,
            "Round1InjIsolevel": 2.5,
            "FirstInjRecovery": 35,
            "FirstInjectionWeightBefor": 26.5,
            "FirstInjectionWeightAfter": 29.0,
            "WorkStation1stInjection": "SWS 5",
            "SurgeryStatus": "Ready for Feedback",
        }

        cls.hp_cran_model = NSB2023List.model_validate(
            cls.hp_cran_surgery_data
        )
        cls.hp_cran_mapper = MappedNSBList(nsb=cls.hp_cran_model)

        cls.fiber_model = NSB2023List.model_validate(
            cls.fiber_implant_surgery_data
        )
        cls.fiber_mapper = MappedNSBList(nsb=cls.fiber_model)

        cls.fiber_followup_model = NSB2023List.model_validate(
            cls.fiber_followup_surgery_data
        )
        cls.fiber_followup_mapper = MappedNSBList(nsb=cls.fiber_followup_model)

        # Suppress warnings from setup
        with (
            pytest.warns(UserWarning, match="Pydantic serializer warnings"),
        ):
            cls.hp_cran_surgeries = cls.hp_cran_mapper.get_surgeries()
            cls.fiber_surgeries = cls.fiber_mapper.get_surgeries()
            cls.fiber_followup_surgeries = (
                cls.fiber_followup_mapper.get_surgeries()
            )

    def test_get_surgeries_basic_structure_hp_cran(self):
        """Test basic surgery creation for headframe/craniotomy"""
        self.assertIsInstance(self.hp_cran_surgeries, list)
        self.assertGreater(len(self.hp_cran_surgeries), 0)

        for surgery in self.hp_cran_surgeries:
            self.assertIsInstance(surgery, Surgery)
            self.assertIsNotNone(surgery.experimenters)
            self.assertGreater(len(surgery.experimenters), 0)

    def test_get_surgeries_basic_structure_fiber(self):
        """Test basic surgery creation for fiber implants"""
        self.assertIsInstance(self.fiber_surgeries, list)
        self.assertGreater(len(self.fiber_surgeries), 0)

        for surgery in self.fiber_surgeries:
            self.assertIsInstance(surgery, Surgery)
            self.assertIsNotNone(surgery.experimenters)
            self.assertGreater(len(surgery.experimenters), 0)

    def test_get_surgeries_with_multiple_procedures(self):
        """Test surgery with headframe and craniotomy procedures"""
        combined_surgery = next(
            (
                s
                for s in self.hp_cran_surgeries
                if any(isinstance(p, Headframe) for p in s.procedures)
                and any(isinstance(p, Craniotomy) for p in s.procedures)
            ),
            None,
        )
        self.assertIsNotNone(combined_surgery)
        self.assertIsNotNone(combined_surgery.anaesthesia)
        self.assertEqual(
            combined_surgery.anaesthesia.anaesthetic_type, "isoflurane"
        )

    def test_surgery_during_info_initial(self):
        """Test surgery during info for initial surgery"""
        during_info = self.fiber_mapper.surgery_during_info(During.INITIAL)

        self.assertIsNotNone(during_info.start_date)
        self.assertEqual(str(during_info.start_date), "2022-03-15")
        self.assertEqual(during_info.anaesthetic_duration_in_minutes, 90)
        self.assertEqual(during_info.recovery_time, 30.0)
        self.assertEqual(during_info.anaesthetic_level, 1.8)

    def test_surgery_during_info_followup(self):
        """Test surgery during info for follow-up surgery"""
        during_info = self.fiber_followup_mapper.surgery_during_info(
            During.FOLLOW_UP
        )

        self.assertIsNotNone(during_info.start_date)
        self.assertEqual(str(during_info.start_date), "2022-03-15")
        self.assertEqual(during_info.anaesthetic_duration_in_minutes, 90)
        self.assertEqual(during_info.recovery_time, 35.0)
        self.assertEqual(during_info.anaesthetic_level, 2.5)
        self.assertEqual(during_info.workstation_id, "SWS 5")
        self.assertEqual(during_info.weight_prior, 26.5)
        self.assertEqual(during_info.weight_post, 29.0)

    def test_determine_surgery_coordinate_system_hp_cran(self):
        """Test coordinate system determination for headframe/craniotomy"""
        coord_sys = self.hp_cran_mapper.determine_surgery_coordinate_system(
            During.INITIAL
        )
        self.assertIsNotNone(coord_sys)
        self.assertIn("LAMBDA", coord_sys.name)

    def test_determine_surgery_coordinate_system_fiber(self):
        """Test coordinate system determination for fiber implants"""
        coord_sys = self.fiber_mapper.determine_surgery_coordinate_system(
            During.INITIAL
        )
        self.assertIsNotNone(coord_sys)
        # Depth is a local translation, so the surgery stays in BREGMA_ARI
        self.assertEqual(coord_sys, CoordinateSystemLibrary.BREGMA_ARI)

    def test_map_measured_coordinates(self):
        """Test measured coordinates mapping"""
        coord_sys_3d = CoordinateSystem(
            name="LAMBDA_ARI",
            origin=Origin.LAMBDA,
            axis_unit=SizeUnit.MM,
            axes=[
                Axis(name=AxisName.AP, direction=Direction.PA),
                Axis(name=AxisName.ML, direction=Direction.LR),
                Axis(name=AxisName.SI, direction=Direction.SI),
            ],
        )
        measured = MappedNSBList.map_measured_coordinates(
            Decimal("4.5"), coord_sys_3d
        )
        self.assertIsNotNone(measured)
        self.assertIn(Origin.BREGMA, measured)
        self.assertEqual(len(measured[Origin.BREGMA].translation), 3)

        # Test with a BREGMA coordinate system
        measured_bregma = MappedNSBList.map_measured_coordinates(
            Decimal("4.5"), CoordinateSystemLibrary.BREGMA_ARI
        )
        self.assertIsNotNone(measured_bregma)
        self.assertIn(Origin.LAMBDA, measured_bregma)
        self.assertEqual(
            measured_bregma[Origin.LAMBDA].translation,
            [Decimal("-4.5"), 0, 0],
        )

        coord_sys_other = CoordinateSystem(
            name="C1C2_ARD",
            origin=Origin.BETWEEN_C1_C2,
            axis_unit=SizeUnit.MM,
            axes=[
                Axis(name=AxisName.AP, direction=Direction.PA),
                Axis(name=AxisName.ML, direction=Direction.LR),
                Axis(name=AxisName.SI, direction=Direction.SI),
            ],
        )
        measured_other = MappedNSBList.map_measured_coordinates(
            Decimal("4.5"), coord_sys_other
        )
        self.assertIsNone(measured_other)

    def test_fiber_probe_integration_full_surgery(self):
        """Test full fiber probe workflow in surgery creation"""
        self.assertEqual(len(self.fiber_surgeries), 1)
        surgery = self.fiber_surgeries[0]

        probe_implants = [
            p for p in surgery.procedures if isinstance(p, ProbeImplant)
        ]
        self.assertEqual(len(probe_implants), 2)

        probe_names = [p.implanted_device.name for p in probe_implants]
        self.assertIn("Fiber_0", probe_names)
        self.assertIn("Fiber_1", probe_names)
        for probe_implant in probe_implants:
            fiber_probe = probe_implant.implanted_device
            self.assertIsInstance(fiber_probe, FiberProbe)
            self.assertIsNotNone(fiber_probe.name)
            self.assertIsNotNone(fiber_probe.total_length)

    def test_get_surgeries_no_procedures(self):
        """Test when there are no procedures to map"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 27,
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "SurgeryStatus": "Ready for Feedback",
        }
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)
        surgeries = mapper.get_surgeries()

        self.assertEqual(len(surgeries), 0)

    def test_get_surgeries_protocol_fallback(self):
        """Test IACUC protocol fallback to Protocol field"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 28,
            "Date_x0020_of_x0020_Surgery": "2022-01-03T08:00:00Z",
            "Headpost": "Visual Ctx",
            "HeadpostType": "Mesoscope",
            "Headpost_x0020_Perform_x0020_Dur": "Initial Surgery",
            "Procedure": "HP Only",
            "Protocol": "2119 - Training and qualification of animal users",
            "Test1LookupId": 2846,
            "SurgeryStatus": "Ready for Feedback",
        }
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)
        surgeries = mapper.get_surgeries()

        self.assertGreater(len(surgeries), 0)
        self.assertEqual(surgeries[0].ethics_review_id, "2119")

    def test_get_surgeries_validation_error_surgery_object_initial(self):
        """Test initial surgery object with ValidationError fallback"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 20,
            "Date_x0020_of_x0020_Surgery": "2022-01-03T08:00:00Z",
            "Headpost": "Visual Ctx",
            "HeadpostType": "Mesoscope",
            "Headpost_x0020_Perform_x0020_Dur": "Initial Surgery",
            "Procedure": "HP Only",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "Test1LookupId": 2846,
            "SurgeryStatus": "Ready for Feedback",
        }
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)
        surgeries = mapper.get_surgeries()

        self.assertGreater(len(surgeries), 0)
        self.assertIsInstance(surgeries[0], Surgery)

    def test_get_surgeries_validation_error_surgery_object_followup(self):
        """Test followup surgery object with ValidationError fallback"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 21,
            "Date1stInjection": "2022-03-15T08:00:00Z",
            "Burr_x0020_hole_x0020_1": "Injection",
            "Virus_x0020_M_x002f_L": 2.0,
            "Virus_x0020_A_x002f_P": 3.0,
            "Virus_x0020_D_x002f_V": 4.0,
            "Burr1_x0020_Perform_x0020_During": "Follow up Surgery",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "test_x0020_1st_x0020_round_x0020_LookupId": 2847,
            "SurgeryStatus": "Ready for Feedback",
        }
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)
        surgeries = mapper.get_surgeries()

        self.assertGreater(len(surgeries), 0)
        self.assertIsInstance(surgeries[0], Surgery)

    def test_get_surgeries_multiple_burr_holes_different_during(self):
        """Test multiple burr holes with different during values"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 24,
            "Date_x0020_of_x0020_Surgery": "2022-01-03T08:00:00Z",
            "Date1stInjection": "2022-03-15T08:00:00Z",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "Test1LookupId": 2846,
            "test_x0020_1st_x0020_round_x0020_LookupId": 2847,
            "Burr_x0020_hole_x0020_1": "Injection",
            "Virus_x0020_M_x002f_L": 2.0,
            "Virus_x0020_A_x002f_P": 3.0,
            "Virus_x0020_D_x002f_V": 4.0,
            "Burr1_x0020_Perform_x0020_During": "Initial Surgery",
            "Burr_x0020_hole_x0020_2": "Injection",
            "ML2ndInj": 1.5,
            "AP2ndInj": 2.5,
            "DV2ndInj": 3.5,
            "Burr2_x0020_Perform_x0020_During": "Follow up Surgery",
            "SurgeryStatus": "Ready for Feedback",
        }
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)
        surgeries = mapper.get_surgeries()

        # Should have both initial and followup surgeries
        self.assertEqual(len(surgeries), 2)
        initial_surgery = next(
            (
                s
                for s in surgeries
                if s.start_date
                and s.start_date.year == 2022
                and s.start_date.month == 1
            ),
            None,
        )
        followup_surgery = next(
            (
                s
                for s in surgeries
                if s.start_date
                and s.start_date.year == 2022
                and s.start_date.month == 3
            ),
            None,
        )
        self.assertIsNotNone(initial_surgery)
        self.assertIsNotNone(followup_surgery)

    def test_get_surgeries_anaesthesia_per_burr_hole(self):
        """Test that anaesthesia is updated per burr hole"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 29,
            "Date_x0020_of_x0020_Surgery": "2022-01-03T08:00:00Z",
            "Burr_x0020_hole_x0020_1": "Injection",
            "Virus_x0020_M_x002f_L": 2.0,
            "Virus_x0020_A_x002f_P": 3.0,
            "Virus_x0020_D_x002f_V": 4.0,
            "Burr1_x0020_Perform_x0020_During": "Initial Surgery",
            "Iso_x0020_On": 1.5,
            "HPIsoLevel": 2.0,
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "Test1LookupId": 2846,
            "SurgeryStatus": "Ready for Feedback",
        }
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)
        surgeries = mapper.get_surgeries()

        self.assertGreater(len(surgeries), 0)
        surgery = surgeries[0]
        self.assertIsNotNone(surgery.anaesthesia)
        self.assertEqual(surgery.anaesthesia.level, Decimal("2.0"))

    def test_get_surgeries_no_surgery_status(self):
        """Test get_surgeries when surgery status is NO_SURGERY"""
        nsb_data = deepcopy(self.hp_cran_surgery_data)
        nsb_data["SurgeryStatus"] = "No Surgery"
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)
        surgeries = mapper.get_surgeries()
        self.assertEqual(len(surgeries), 0)

    def test_get_surgeries_none_surgery_status(self):
        """Test get_surgeries when surgery status is None"""
        nsb_data = deepcopy(self.fiber_implant_surgery_data)
        nsb_data["SurgeryStatus"] = None
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)
        surgeries = mapper.get_surgeries()
        self.assertEqual(len(surgeries), 0)


class TestNSB2023CoordinateMapping(TestCase):
    """Tests coordinate and transform mapping"""

    ENTRY = Translation(translation=[1.5, 2.0, 0])
    ROTATION = Rotation(angles=[10.0, 0, 0], angles_unit=AngleUnit.DEG)

    @staticmethod
    def _local(translation):
        """A depth translation from the entry point"""
        return Translation(
            translation=translation,
            reference_coordinate_system=ReferenceCoordinateSystem.LOCAL,
        )

    def test_map_burr_hole_transforms_with_depth(self):
        """Depth is a local +SI translation after the entry and rotation"""
        transforms = MappedNSBList._map_burr_hole_transforms(
            angle=Decimal("10"),
            ml=Decimal("2.0"),
            ap=Decimal("1.5"),
            depth=[Decimal("3.0")],
        )
        self.assertEqual(
            transforms,
            [[self.ENTRY, self.ROTATION, self._local([0, 0, 3.0])]],
        )

    def test_map_burr_hole_transforms_multiple_depths(self):
        """Each depth gets its own transform from the same entry point"""
        transforms = MappedNSBList._map_burr_hole_transforms(
            angle=Decimal("10"),
            ml=Decimal("2.0"),
            ap=Decimal("1.5"),
            depth=[Decimal("3.5"), Decimal("4.0")],
        )
        self.assertEqual(
            transforms,
            [
                [self.ENTRY, self.ROTATION, self._local([0, 0, 3.5])],
                [self.ENTRY, self.ROTATION, self._local([0, 0, 4.0])],
            ],
        )

    def test_map_burr_hole_transforms_along_probe(self):
        """A probe's depth runs down its -Y axis"""
        transforms = MappedNSBList._map_burr_hole_transforms(
            angle=Decimal("10"),
            ml=Decimal("2.0"),
            ap=Decimal("1.5"),
            depth=[Decimal("3.0")],
            along_probe=True,
        )
        self.assertEqual(
            transforms,
            [[self.ENTRY, self.ROTATION, self._local([0, -3.0, 0])]],
        )

    def test_map_burr_hole_transforms_without_depth(self):
        """Without a depth there is no local translation"""
        transforms = MappedNSBList._map_burr_hole_transforms(
            angle=Decimal("10"),
            ml=Decimal("2.0"),
            ap=Decimal("1.5"),
            depth=None,
        )
        self.assertEqual(transforms, [[self.ENTRY, self.ROTATION]])

    def test_map_burr_hole_transforms_all_coords_missing(self):
        """If AP/ML/DV are all None, translation should be empty."""
        transforms = MappedNSBList._map_burr_hole_transforms(
            angle=Decimal("10"),
            ml=None,
            ap=None,
            depth=None,
        )

        self.assertEqual(len(transforms), 1)
        translation, rotation = transforms[0]
        self.assertEqual(translation.translation, [])
        self.assertEqual(rotation.angles, [10.0, 0.0, 0.0])

    def test_map_burr_hole_transforms_missing_angle(self):
        """If angle is None, no Rotation is added to any transform."""
        for depth in [[Decimal("3.0"), Decimal("4.0")], None]:
            with self.subTest(depth=depth):
                transforms = MappedNSBList._map_burr_hole_transforms(
                    angle=None,
                    ml=Decimal("2.0"),
                    ap=Decimal("1.5"),
                    depth=depth,
                )
                for transform in transforms:
                    self.assertTrue(
                        all(isinstance(t, Translation) for t in transform)
                    )
        transforms = MappedNSBList._map_burr_hole_transforms(
            angle=None,
            ml=None,
            ap=None,
            depth=None,
        )
        self.assertEqual(len(transforms), 1)
        self.assertEqual(len(transforms[0]), 1)
        self.assertEqual(transforms[0][0].translation, [])

    def test_map_burr_hole_transforms_zero_angle(self):
        """An explicit 0 angle still produces a Rotation."""
        transforms = MappedNSBList._map_burr_hole_transforms(
            angle=Decimal("0"),
            ml=Decimal("2.0"),
            ap=Decimal("1.5"),
            depth=[Decimal("3.0")],
        )
        self.assertEqual(len(transforms[0]), 3)
        self.assertEqual(transforms[0][1].angles, [0.0, 0.0, 0.0])

    def test_map_burr_hole_transforms_missing_ap_ml_with_dv(self):
        """If any coordinate exists, keep missing values as None, not zero."""
        transforms = MappedNSBList._map_burr_hole_transforms(
            angle=Decimal("10"),
            ml=None,
            ap=None,
            depth=[Decimal("3.0")],
        )

        self.assertEqual(len(transforms), 1)
        entry, _, depth = transforms[0]
        self.assertEqual(entry.translation, [None, None, 0])
        self.assertEqual(depth, self._local([0, 0, 3.0]))

    def test_map_burr_hole_dv_list(self):
        """Test DV coordinate list mapping"""
        # All values present
        dv_list = MappedNSBList._map_burr_hole_dv(
            Decimal("3.0"), Decimal("4.0"), Decimal("5.0")
        )
        self.assertEqual(
            dv_list, [Decimal("3.0"), Decimal("4.0"), Decimal("5.0")]
        )

        # Some None values
        dv_list_partial = MappedNSBList._map_burr_hole_dv(
            Decimal("3.0"), Decimal("4.0"), None
        )
        self.assertEqual(dv_list_partial, [Decimal("3.0"), Decimal("4.0")])

        # All None
        dv_list_none = MappedNSBList._map_burr_hole_dv(None, None, None)
        self.assertIsNone(dv_list_none)

    def test_determine_surgery_coordinate_system_bregma_ari(self):
        """Test BREGMA_ARI is returned when systems have ARI but not LAMBDA"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 40,
            "Date_x0020_of_x0020_Surgery": "2022-01-03T08:00:00Z",
            "Burr_x0020_hole_x0020_1": "Injection",
            "Virus_x0020_M_x002f_L": 2.0,
            "Virus_x0020_A_x002f_P": 3.0,
            "Burr1_x0020_Perform_x0020_During": "Initial Surgery",
            "Burr_x0020_hole_x0020_2": "Injection",
            "ML2ndInj": 1.5,
            "AP2ndInj": 2.5,
            "Burr2_x0020_Perform_x0020_During": "Initial Surgery",
            "IACUC_x0020_Protocol_x0020__x002": "2103",
            "Test1LookupId": 2846,
            "SurgeryStatus": "Ready for Feedback",
        }
        nsb_model = NSB2023List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)
        coord_sys = mapper.determine_surgery_coordinate_system(During.INITIAL)

        self.assertIsNotNone(coord_sys)
        self.assertEqual(coord_sys, CoordinateSystemLibrary.BREGMA_ARI)


class TestNSB2023ThermistorMapping(TestCase):
    """Tests thermistor implant mapping"""

    @classmethod
    def setUpClass(cls):
        """Create test data once for all tests"""
        cls.thermistor_data = {
            "FileSystemObjectType": 0,
            "Id": 50,
            "Headpost": "WHC (Full ring)",
            "HeadpostType": "WHC NP",
            "Headpost_x0020_Perform_x0020_Dur": "Initial Surgery",
            "Procedure": "Thermistor Implant (with Headpost)",
            "Thermistor": "Yes",
            "Date_x0020_of_x0020_Surgery": "2026-12-14",
            "Date1stInjection": "2026-12-21",
            "IACUC_x0020_Protocol_x0020__x002": "2414",
            "Burr1_x0020_Perform_x0020_During": "Initial Surgery",
            "SurgeryStatus": "Ready for Feedback",
        }
        cls.expected_implant = DeviceImplant(
            implanted_device=Device(
                name="Thermistor wire",
                manufacturer=Organization.TE_CONNECTIVITY,
                model="GAG22K7MCD419",
                notes="",
            ),
            relative_position=[
                AnatomicalRelative.ANTERIOR,
                AnatomicalRelative.RIGHT,
            ],
            local_coordinate_system=CoordinateSystem(
                name="THERMISTOR",
                origin=Origin.TIP,
                axis_unit=SizeUnit.MM,
                axes=[],
            ),
            transform=[Translation(translation=[3.1, 0.5])],
        )

    def _get_surgeries(self, **updates) -> List[Surgery]:
        """Maps the thermistor row, with updated fields, to surgeries."""
        nsb_data = {**self.thermistor_data, **updates}
        nsb_model = NSB2023List.model_validate(nsb_data)
        return MappedNSBList(nsb=nsb_model).get_surgeries()

    def _assert_thermistor_surgery(
        self, surgery: Surgery, start_date: Optional[str]
    ):
        """Checks a second Surgery that holds only the thermistor implant."""
        self.assertEqual(
            start_date, surgery.start_date and str(surgery.start_date)
        )
        self.assertEqual(["NSB"], surgery.experimenters)
        self.assertEqual("2414", surgery.ethics_review_id)
        self.assertEqual([self.expected_implant], surgery.procedures)
        self._assert_thermistor_coordinates(surgery)
        self.assertIsNone(surgery.measured_coordinates)

    def _assert_thermistor_coordinates(self, surgery: Surgery):
        """Check the landmark independently of the mapper constant."""
        self.assertEqual(
            MouseAnatomyModel(
                name="frontonasal suture",
                registry=Registry.EMAPA,
                registry_identifier="35359",
            ),
            surgery.global_coordinate_system.origin,
        )
        self.assertNotIn("coordinate_system", surgery.model_fields_set)

    def test_has_thermistor_implant(self):
        """Test detection of thermistor implant from the Thermistor field"""
        test_cases = [("Yes", True), ("No", False), (None, False)]
        for thermistor, expected in test_cases:
            with self.subTest(thermistor=thermistor):
                nsb_model = NSB2023List.model_validate(
                    {**self.thermistor_data, "Thermistor": thermistor}
                )
                mapper = MappedNSBList(nsb=nsb_model)
                self.assertEqual(expected, mapper.has_thermistor_implant())

    def test_get_surgeries_thermistor_with_headpost(self):
        """Test thermistor implant is added to the headframe surgery"""
        surgeries = self._get_surgeries()

        self.assertEqual(1, len(surgeries))
        surgery = surgeries[0]
        self.assertIsInstance(Surgery.model_validate(surgery), Surgery)
        self.assertEqual("2026-12-14", str(surgery.start_date))
        self.assertEqual(2, len(surgery.procedures))
        self.assertIsInstance(surgery.procedures[0], Headframe)
        self.assertEqual(self.expected_implant, surgery.procedures[1])
        self._assert_thermistor_coordinates(surgery)
        self.assertIsNone(surgery.measured_coordinates)

    def test_get_surgeries_thermistor_whc_np(self):
        """Test thermistor implant is added to a surgery with a craniotomy"""
        surgeries = self._get_surgeries(
            **{
                "Procedure": "WHC NP + Thermistor Implant",
                "CraniotomyType": "WHC NP",
                "Craniotomy_x0020_Perform_x0020_D": "Initial Surgery",
            }
        )

        self.assertEqual(1, len(surgeries))
        surgery = surgeries[0]
        self.assertIsInstance(Surgery.model_validate(surgery), Surgery)
        self.assertEqual(
            [Headframe, Craniotomy, Headframe, DeviceImplant],
            [type(procedure) for procedure in surgery.procedures],
        )
        self.assertEqual(self.expected_implant, surgery.procedures[3])
        self.assertEqual(
            FRONTNASAL_SUTURE_AR, surgery.global_coordinate_system
        )

    def test_get_surgeries_thermistor_hp_inj(self):
        """Test thermistor second surgery with an injection"""
        surgeries = self._get_surgeries(
            **{
                "Procedure": "HP + INJ + Thermistor Implant",
                "Burr_x0020_hole_x0020_1": "Injection",
                "Virus_x0020_M_x002f_L": 2.0,
                "Virus_x0020_A_x002f_P": 3.0,
                "Virus_x0020_Hemisphere": "Right",
                "Inj1Type": "Nanoject (Pressure)",
                "inj1volperdepth": 500.0,
            }
        )

        self.assertEqual(2, len(surgeries))
        surgery = surgeries[0]
        self.assertEqual("2026-12-14", str(surgery.start_date))
        self.assertEqual(
            [Headframe, BrainInjection],
            [type(procedure) for procedure in surgery.procedures],
        )
        self.assertEqual(
            [[Translation(translation=[3.0, 2.0, 0])]],
            surgery.procedures[1].coordinates,
        )
        self.assertEqual(
            CoordinateSystemLibrary.BREGMA_ARI,
            surgery.global_coordinate_system,
        )
        self.assertIsInstance(Surgery.model_validate(surgeries[1]), Surgery)
        self._assert_thermistor_surgery(surgeries[1], "2026-12-14")

    def test_get_surgeries_no_thermistor(self):
        """Test the procedure name alone does not add a thermistor implant"""
        surgeries = self._get_surgeries(Thermistor="No")

        self.assertEqual(1, len(surgeries))
        surgery = surgeries[0]
        self.assertEqual(
            [Headframe], [type(procedure) for procedure in surgery.procedures]
        )
        self.assertEqual(
            CoordinateSystemLibrary.BREGMA_ARI,
            surgery.global_coordinate_system,
        )

    def test_get_surgeries_thermistor_measured_coordinates(self):
        """Test thermistor second surgery with measured coordinates"""
        surgeries = self._get_surgeries(Breg2Lamb=4.5)

        self.assertEqual(2, len(surgeries))
        surgery = surgeries[0]
        self.assertEqual(
            [Headframe], [type(procedure) for procedure in surgery.procedures]
        )
        self.assertEqual(
            {Origin.LAMBDA: Translation(translation=[-4.5, 0, 0])},
            surgery.measured_coordinates,
        )
        self.assertEqual(
            CoordinateSystemLibrary.BREGMA_ARI,
            surgery.global_coordinate_system,
        )
        self._assert_thermistor_surgery(surgeries[1], "2026-12-14")

    def test_get_surgeries_thermistor_second_surgery_no_date(self):
        """Test the second thermistor surgery without during info"""
        surgeries = self._get_surgeries(
            **{"Headpost_x0020_Perform_x0020_Dur": None, "Breg2Lamb": 4.5}
        )

        self.assertEqual(2, len(surgeries))
        self.assertEqual(
            [Headframe],
            [type(procedure) for procedure in surgeries[0].procedures],
        )
        self._assert_thermistor_surgery(surgeries[1], None)

    def test_get_surgeries_thermistor_followup(self):
        """Test thermistor implant follows the headpost to the follow-up"""
        surgeries = self._get_surgeries(
            **{"Headpost_x0020_Perform_x0020_Dur": "Follow up Surgery"}
        )

        self.assertEqual(1, len(surgeries))
        surgery = surgeries[0]
        self.assertIsInstance(Surgery.model_validate(surgery), Surgery)
        self.assertEqual("2026-12-21", str(surgery.start_date))
        self.assertIsInstance(surgery.procedures[0], Headframe)
        self.assertEqual(self.expected_implant, surgery.procedures[1])
        self.assertEqual(
            FRONTNASAL_SUTURE_AR, surgery.global_coordinate_system
        )

    def test_get_surgeries_thermistor_in_other_procedures(self):
        """Test thermistor without during info goes to other_procedures"""
        surgeries = self._get_surgeries(
            **{"Headpost_x0020_Perform_x0020_Dur": None}
        )

        self.assertEqual(1, len(surgeries))
        surgery = surgeries[0]
        self.assertIsNone(surgery.start_date)
        self.assertIsInstance(surgery.procedures[0], Headframe)
        self.assertEqual(self.expected_implant, surgery.procedures[1])
        self.assertEqual(
            FRONTNASAL_SUTURE_AR, surgery.global_coordinate_system
        )


class TestNSB2023StringParsers(TestCase):
    """Tests text field parsers in NSB2023Mapping class. Certain fields, such
    as AP2ndInj, allow the users to input text freely. This has led to entries
    like '+0.8 ANT', '+1.8', ;-3.8mm', etc."""

    @classmethod
    def setUpClass(cls):
        """Load json files before running tests."""
        cls.string_entries = cls._load_json_file()
        cls.blank_model = MappedNSBList(nsb=NSB2023List.model_construct())

    @staticmethod
    def _load_json_file() -> dict:
        """Reads raw data and expected data into json"""
        with open(TEST_EXAMPLES) as f:
            contents = json.load(f)
        return contents

    def _test_parser(self, keys: List[str], parser: Callable) -> None:
        """
        Helper function to test a parser againsts a list of keys in resource
        json file.
        Parameters
        ----------
        keys : List[str]
          Keys of the json fields we want to check
        parser : Callable
          The parser method we want to test

        Returns
        -------
        None
          Will raise an assertion error if the parsers return unexpected values

        """
        for k in keys:
            expected_entries = self.string_entries[k]["unique_entries"]
            for example_key, example_val in expected_entries.items():
                expected = example_val
                actual = parser(example_key)
                self.assertEqual(expected, actual)
        self.assertIsNone(parser(None))

    def test_current_parser(self):
        """Checks that current fields are parsed correctly"""

        c_keys = ["Inj1Current", "Inj2Current", "Inj3Current", "Inj4Current"]
        self._test_parser(c_keys, self.blank_model._parse_current_str)

    def test_length_of_time_parser(self):
        """Checks that length-of-time fields are parsed correctly"""

        lt_keys = [
            "Inj1IontoTime",
            "Inj2IontoTime",
            "Inj3IontoTime",
            "Inj4IontoTime",
        ]
        self._test_parser(lt_keys, self.blank_model._parse_length_of_time_str)

    def test_parse_basic_decimal_str_invalid(self):
        """Test parsing invalid strings returns None"""
        invalid_inputs = [
            "invalid",
            "abc123",
            "12.34.56",
            "1e10e5",
            "",
            "   ",
            "3.14 extra",
            "text 5.0",
        ]
        for invalid_input in invalid_inputs:
            with self.subTest(input=invalid_input):
                result = self.blank_model._parse_basic_decimal_str(
                    invalid_input
                )
                self.assertIsNone(result)


if __name__ == "__main__":
    unittest_main()
