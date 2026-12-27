"""Tests NSB 2019 data model is parsed correctly"""

import json
from copy import deepcopy
from pathlib import Path
from typing import Callable, List
from unittest import TestCase
from unittest import main as unittest_main

import pytest
from aind_data_schema.components.configs import ProbeConfig
from aind_data_schema.components.coordinates import (
    CoordinateSystemLibrary,
    Origin,
    ReferenceCoordinateSystem,
    Rotation,
    Translation,
)
from aind_data_schema.components.devices import FiberProbe
from aind_data_schema.components.injection_procedures import (
    InjectionProfile,
)
from aind_data_schema.components.subject_procedures import Surgery
from aind_data_schema.components.surgery_procedures import (
    BrainInjection,
    Craniotomy,
    CraniotomyType,
    Headframe,
    ProbeImplant,
)
from aind_data_schema_models.coordinates import AnatomicalRelative
from aind_data_schema_models.units import (
    AngleUnit,
    CurrentUnit,
    TimeUnit,
    VolumeUnit,
)
from aind_sharepoint_service_async_client.models.nsb2019_list import (
    NSB2019List,
)

from aind_metadata_service_server.mappers.nsb2019 import (
    InjectionType,
    MappedNSBList,
)

TEST_DIR = Path(__file__).parent / ".."
TEST_EXAMPLES = (
    TEST_DIR / "resources" / "nsb2019" / "nsb2019_string_entries.json"
)


class TestNSB2019BasicMapping(TestCase):
    """Tests basic NSB2019 mapping functionality"""

    @classmethod
    def setUpClass(cls):
        """Create test data once for all tests"""
        cls.basic_nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 5554,
            "Date_x0020_of_x0020_Surgery": "2022-12-06T08:00:00Z",
            "Weight_x0020_before_x0020_Surger": "19.1",
            "Weight_x0020_after_x0020_Surgery": "19.2",
            "HpWorkStation": "SWS 3",
            "IACUC_x0020_Protocol_x0020__x002": "2115",
            "Breg2Lamb": "4",
            "AuthorId": 187,
            "Date2ndInjection": None,
            "SurgeryStatus": "Ready for Feedback",
        }
        cls.nsb_model = NSB2019List.model_validate(cls.basic_nsb_data)
        cls.mapper = MappedNSBList(nsb=cls.nsb_model)

    def test_map_experimenter_full_name(self):
        """Test experimenter full name mapping"""
        self.assertEqual(self.mapper.aind_experimenter_full_name, "NSB-187")
        nsb_model_no_author = NSB2019List.model_validate(
            {"FileSystemObjectType": 0, "Id": 1}
        )
        mapper_no_author = MappedNSBList(nsb=nsb_model_no_author)
        self.assertEqual(mapper_no_author.aind_experimenter_full_name, "NSB")

    def test_map_anaesthetic_type(self):
        """Test anaesthetic type is always isoflurane"""
        self.assertEqual(self.mapper.aind_anaesthetic_type, "isoflurane")

    def test_map_iacuc_protocol(self):
        """Test IACUC protocol mapping"""
        self.assertEqual(self.mapper.aind_iacuc_protocol, "2115")

    def test_map_surgery_date(self):
        """Test surgery date mapping"""
        self.assertIsNotNone(self.mapper.aind_date_of_surgery)
        self.assertEqual(str(self.mapper.aind_date_of_surgery), "2022-12-06")
        self.assertIsNone(self.mapper.aind_date2nd_injection)

    def test_map_animal_weights(self):
        """Test animal weight mappings"""
        self.assertEqual(self.mapper.aind_weight_before_surger, 19.1)
        self.assertEqual(self.mapper.aind_weight_after_surgery, 19.2)

    def test_map_workstation_id(self):
        """Test workstation ID mapping"""
        self.assertEqual(self.mapper.aind_hp_work_station, "SWS 3")

    def test_map_bregma_lambda_distance(self):
        """Test bregma-lambda distance returns absolute value"""
        self.assertEqual(self.mapper.aind_breg2_lamb, 4.0)

        # Test with negative value
        test_data = deepcopy(self.basic_nsb_data)
        test_data["Breg2Lamb"] = "-4.5"
        nsb_model = NSB2019List.model_validate(test_data)
        mapper = MappedNSBList(nsb=nsb_model)
        self.assertEqual(mapper.aind_breg2_lamb, 4.5)


class TestNSB2019HeadframeMapping(TestCase):
    """Tests headframe procedure mapping"""

    @classmethod
    def setUpClass(cls):
        """Create test data once for all tests"""
        cls.headframe_data = {
            "FileSystemObjectType": 0,
            "Id": 5554,
            "HeadpostType": "AI Straight Headbar",
            "Procedure": "HP+Injection+Optic Fiber Implant",
            "Date_x0020_of_x0020_Surgery": "2022-12-06T08:00:00Z",
            "IACUC_x0020_Protocol_x0020__x002": "2115",
            "SurgeryStatus": "Ready for Feedback",
        }
        cls.nsb_model = NSB2019List.model_validate(cls.headframe_data)
        cls.mapper = MappedNSBList(nsb=cls.nsb_model)

    def test_map_headframe_type(self):
        """Test AI Straight Headbar type mapping"""
        head_post_info = self.mapper.aind_headpost_type
        self.assertIsNotNone(head_post_info)
        self.assertEqual(head_post_info.headframe_type, "AI Straight Headbar")

    def test_has_head_frame_procedure(self):
        """Test detection of headframe procedure"""
        self.assertTrue(self.mapper.has_head_frame_procedure)

    def test_map_headframe_procedure(self):
        """Test creation of Headframe procedure"""
        headframe = self.mapper.get_head_frame_procedure()
        self.assertIsInstance(headframe, Headframe)
        self.assertEqual(headframe.object_type, "Headframe")
        self.assertEqual(headframe.headframe_type, "AI Straight Headbar")

    def test_map_different_headframe_types(self):
        """Test various headframe type mappings"""
        test_cases = [
            (
                "CAM-style headframe (0160-100-10 Rev A)",
                "CAM-style",
                "0160-100-10 Rev A",
            ),
            (
                "Neuropixel-style headframe (0160-100-10/0160-200-36)",
                "Neuropixel-style",
                "0160-100-10",
            ),
            (
                (
                    "Mesoscope-style well with NGC-style headframe"
                    " (0160-200-20/0160-100-10)"
                ),
                "NGC-style",
                "0160-100-10",
            ),
            (
                "NGC-style headframe, no well (0160-100-10)",
                "NGC-style",
                "0160-100-10",
            ),
            ("WHC #42 with Neuropixel well and well cap", "WHC #42", "42"),
        ]

        for headpost_str, expected_type, expected_part in test_cases:
            with self.subTest(headpost=headpost_str):
                test_data = deepcopy(self.headframe_data)
                test_data["HeadpostType"] = headpost_str

                nsb_model = NSB2019List.model_validate(test_data)
                mapper = MappedNSBList(nsb=nsb_model)

                head_post = mapper.aind_headpost_type
                self.assertEqual(head_post.headframe_type, expected_type)
                if expected_part:
                    self.assertEqual(
                        head_post.headframe_part_number, expected_part
                    )


class TestNSB2019CraniotomyMapping(TestCase):
    """Tests craniotomy procedure mapping"""

    @classmethod
    def setUpClass(cls):
        """Create test data once for all tests"""
        cls.craniotomy_data = {
            "FileSystemObjectType": 0,
            "Id": 5554,
            "CraniotomyType": "Visual Cortex 5mm",
            "Procedure": "HP+C Neuropixel style",
            "HpLoc": "Right",
            "HPDurotomy": "Yes",
            "Date_x0020_of_x0020_Surgery": "2022-12-06T08:00:00Z",
            "IACUC_x0020_Protocol_x0020__x002": "2115",
            "SurgeryStatus": "Ready for Feedback",
        }
        cls.nsb_model = NSB2019List.model_validate(cls.craniotomy_data)
        cls.mapper = MappedNSBList(nsb=cls.nsb_model)

    def test_map_craniotomy_type_5mm(self):
        """Test 5mm craniotomy type mapping"""
        self.assertEqual(
            self.mapper.aind_craniotomy_type, CraniotomyType.CIRCLE
        )

    def test_map_craniotomy_size(self):
        """Test craniotomy size mapping"""
        self.assertEqual(self.mapper.aind_craniotomy_size, 5.0)

    def test_map_craniotomy_size_without_type(self):
        """Test craniotomy size is None when the type is empty"""
        test_data = deepcopy(self.craniotomy_data)
        del test_data["CraniotomyType"]
        mapper = MappedNSBList(nsb=NSB2019List.model_validate(test_data))
        self.assertIsNone(mapper.aind_craniotomy_size)

    def test_map_craniotomy_coordinates(self):
        """Test craniotomy coordinate system mapping"""
        coord_sys = self.mapper.aind_craniotomy_coordinates_reference
        self.assertEqual(coord_sys.name, "LAMBDA_ARI")

        test_data = deepcopy(self.craniotomy_data)
        test_data["CraniotomyType"] = "Frontal Window 3mm"
        nsb_model = NSB2019List.model_validate(test_data)
        mapper = MappedNSBList(nsb=nsb_model)
        no_coord_sys = mapper.aind_craniotomy_coordinates_reference
        self.assertIsNone(no_coord_sys)

    def test_map_craniotomy_position(self):
        """Test craniotomy position mapping"""
        self.assertEqual(self.mapper.aind_hp_loc, AnatomicalRelative.RIGHT)

    def test_craniotomy_procedure_position_is_list(self):
        """Test the craniotomy position is a valid list"""
        craniotomy = self.mapper.get_craniotomy_procedure()
        self.assertEqual([AnatomicalRelative.RIGHT], craniotomy.position)
        Craniotomy.model_validate(craniotomy.model_dump())

    def test_map_dura_removed(self):
        """Test dura removed flag mapping"""
        self.assertTrue(self.mapper.aind_hp_durotomy)

    def test_has_craniotomy_procedure(self):
        """Test detection of craniotomy procedure"""
        self.assertTrue(self.mapper.has_craniotomy_procedure)

    def test_map_craniotomy_procedure(self):
        """Test creation of Craniotomy procedure"""
        craniotomy = self.mapper.get_craniotomy_procedure()
        self.assertIsInstance(craniotomy, Craniotomy)
        self.assertEqual(craniotomy.craniotomy_type, CraniotomyType.CIRCLE)
        self.assertEqual(craniotomy.size, 5.0)
        self.assertTrue(craniotomy.dura_removed)

    def test_map_3mm_craniotomy(self):
        """Test 3mm frontal craniotomy mapping"""
        test_data = deepcopy(self.craniotomy_data)
        test_data["CraniotomyType"] = "Frontal Window 3mm"

        nsb_model = NSB2019List.model_validate(test_data)
        mapper = MappedNSBList(nsb=nsb_model)

        self.assertEqual(mapper.aind_craniotomy_type, CraniotomyType.CIRCLE)
        self.assertEqual(mapper.aind_craniotomy_size, 3.0)


class TestNSB2019InjectionMapping(TestCase):
    """Tests brain injection procedure mapping"""

    @classmethod
    def setUpClass(cls):
        """Create test data once for all tests"""
        cls.injection_data = {
            "FileSystemObjectType": 0,
            "Id": 5554,
            "Procedure": "Stereotaxic Injection",
            "Virus_x0020_A_x002f_P": "-1.6",
            "Virus_x0020_M_x002f_L": "-3.3",
            "Virus_x0020_D_x002f_V": "4.3",
            "Virus_x0020_Hemisphere": "Left",
            "Inj1Type": "Nanoject (Pressure)",
            "Inj1Vol": "400",
            "Inj1LenghtofTime": "5min",
            "Inj1Angle_v2": "0",
            "Date1stInjection": "2022-12-06T08:00:00Z",
            "FirstInjectionWeightBefor": "19.1",
            "FirstInjectionWeightAfter": "19.2",
            "FirstInjectionIsoDuration": "1 hour",
            "IACUC_x0020_Protocol_x0020__x002": "2115",
            "Breg2Lamb": "4",
            "SurgeryStatus": "Ready for Feedback",
        }
        cls.nsb_model = NSB2019List.model_validate(cls.injection_data)
        cls.mapper = MappedNSBList(nsb=cls.nsb_model)

    def test_map_first_injection_properties(self):
        """Test first injection coordinate and property mapping"""
        # Coordinates
        self.assertEqual(self.mapper.aind_virus_a_p, -1.6)
        self.assertEqual(self.mapper.aind_virus_m_l, -3.3)
        self.assertEqual(self.mapper.aind_virus_d_v, 4.3)
        self.assertEqual(
            self.mapper.aind_virus_hemisphere, AnatomicalRelative.LEFT
        )

        # Coordinate system
        self.assertEqual(
            self.mapper.aind_inj1_coordinates_reference,
            CoordinateSystemLibrary.BREGMA_ARI,
        )

        # Injection parameters
        self.assertEqual(self.mapper.aind_inj1_type, InjectionType.NANOJECT)
        self.assertEqual(self.mapper.aind_inj1_vol, 400.0)
        self.assertEqual(self.mapper.aind_inj1_lenghtof_time, 5.0)
        self.assertEqual(self.mapper.aind_inj1_angle_v2, 0.0)

    def test_map_first_injection_dynamics(self):
        """Test first injection dynamics creation"""
        dynamics = self.mapper.aind_inj1_dynamics
        self.assertIsNotNone(dynamics)
        self.assertEqual(dynamics.profile, InjectionProfile.BOLUS)
        self.assertEqual(dynamics.volume, 400.0)
        self.assertEqual(dynamics.duration, 5.0)

    def test_has_first_injection_procedure(self):
        """Test detection of first injection procedure"""
        self.assertTrue(self.mapper.has_injection_procedure)

    def test_recorded_side_controls_injection_rotation(self):
        """Recorded Right takes precedence over negative ML."""
        data = dict(self.injection_data, Inj1angle0="10 degrees")
        data["Virus_x0020_Hemisphere"] = "Right"
        mapper = MappedNSBList(nsb=NSB2019List.model_validate(data))
        injection = mapper.get_first_injection_procedure()
        self.assertEqual(
            injection.relative_position, [AnatomicalRelative.RIGHT]
        )
        self.assertEqual(injection.coordinates[0][1].angles, [10, 0, 0])

    def test_map_first_injection_procedure(self):
        """Test creation of first BrainInjection procedure"""
        injection = self.mapper.get_first_injection_procedure()
        self.assertIsInstance(injection, BrainInjection)
        self.assertEqual(injection.object_type, "Brain injection")
        self.assertIsNotNone(injection.dynamics)

    def test_map_first_iontophoresis_injection(self):
        """Test iontophoresis injection type"""
        test_data = deepcopy(self.injection_data)
        test_data["Inj1Type"] = "Iontophoresis"
        test_data["Inj1Current"] = "5 uA"
        test_data["Inj1AlternatingTime"] = "7/7"

        nsb_model = NSB2019List.model_validate(test_data)
        mapper = MappedNSBList(nsb=nsb_model)
        dynamics = mapper.aind_inj1_dynamics

        self.assertEqual(mapper.aind_inj1_type, InjectionType.IONTOPHORESIS)
        self.assertEqual(mapper.aind_inj1_current, 5.0)
        self.assertEqual(mapper.aind_inj1_alternating_time, "7/7")
        self.assertIsNotNone(dynamics)
        self.assertEqual(dynamics.profile, InjectionProfile.BOLUS)
        self.assertEqual(dynamics.duration, 5.0)
        self.assertEqual(dynamics.duration_unit, TimeUnit.M)
        self.assertEqual(dynamics.injection_current, 5.0)
        self.assertEqual(dynamics.injection_current_unit, CurrentUnit.UA)
        self.assertEqual(dynamics.alternating_current, "7/7")
        self.assertIsNone(dynamics.volume)

    def test_map_first_injection_dynamics_with_validation_error(self):
        """Test first injection dynamics fallback to model_construct"""
        test_data = deepcopy(self.injection_data)
        test_data["Inj1Type"] = "Nanoject (Pressure)"
        test_data["Inj1Vol"] = "invalid_volume"
        test_data["Inj1LenghtofTime"] = "5min"

        nsb_model = NSB2019List.model_validate(test_data)
        mapper = MappedNSBList(nsb=nsb_model)

        dynamics = mapper.aind_inj1_dynamics
        self.assertIsNotNone(dynamics)
        self.assertEqual(dynamics.profile, InjectionProfile.BOLUS)

    def test_map_first_injection_coordinate_system(self):
        """Test first injection coordinate system mapping"""
        # Case 1: LAMBDA_ARI
        test_data = deepcopy(self.injection_data)
        test_data["Virus_x0020_A_x002f_P"] = "Lambda -1.6"
        test_data["Virus_x0020_M_x002f_L"] = "-3.3"
        test_data["Virus_x0020_D_x002f_V"] = "4.3"

        nsb_model = NSB2019List.model_validate(test_data)
        mapper = MappedNSBList(nsb=nsb_model)

        coord_sys = mapper.aind_inj1_coordinates_reference
        self.assertIsNotNone(coord_sys)
        self.assertEqual(coord_sys.name, "LAMBDA_ARI")
        self.assertEqual(coord_sys.origin, Origin.LAMBDA)

        # Case 2: BREGMA_ARI
        test_data["Virus_x0020_A_x002f_P"] = "-1.6"
        test_data["Virus_x0020_D_x002f_V"] = None

        nsb_model = NSB2019List.model_validate(test_data)
        mapper = MappedNSBList(nsb=nsb_model)

        self.assertEqual(
            mapper.aind_inj1_coordinates_reference,
            CoordinateSystemLibrary.BREGMA_ARI,
        )

        # Case 3: BREGMA_ARI
        test_data["Virus_x0020_D_x002f_V"] = "4.3"

        nsb_model = NSB2019List.model_validate(test_data)
        mapper = MappedNSBList(nsb=nsb_model)

        self.assertEqual(
            mapper.aind_inj1_coordinates_reference,
            CoordinateSystemLibrary.BREGMA_ARI,
        )

        # Case 4: None
        test_data["Virus_x0020_A_x002f_P"] = None
        test_data["Virus_x0020_M_x002f_L"] = None

        nsb_model = NSB2019List.model_validate(test_data)
        mapper = MappedNSBList(nsb=nsb_model)

        self.assertIsNone(mapper.aind_inj1_coordinates_reference)

    def test_map_second_injection_properties(self):
        """Test second injection coordinate and property mapping"""
        test_data = deepcopy(self.injection_data)
        test_data["AP2ndInj"] = "-3.05"
        test_data["ML2ndInj"] = "-0.6"
        test_data["DV2ndInj"] = "4.3"
        test_data["Hemisphere2ndInj"] = "Left"
        test_data["Inj2Type"] = "Iontophoresis"
        test_data["Inj2Vol"] = "500"
        test_data["Inj2LenghtofTime"] = "4min"
        test_data["Inj2Current"] = "5 uA"
        test_data["Inj2AlternatingTime"] = "7/7"
        test_data["SecondInjectionWeightAfter"] = "19.3"
        test_data["SecondInjectionWeightBefore"] = "19.2"
        test_data["SecondInjectionIsoDuration"] = "45min"
        test_data["WorkStation2ndInjection"] = "SWS 4"

        nsb_model = NSB2019List.model_validate(test_data)
        mapper = MappedNSBList(nsb=nsb_model)

        self.assertEqual(mapper.aind_ap2nd_inj, -3.05)
        self.assertEqual(mapper.aind_ml2nd_inj, -0.6)
        self.assertEqual(mapper.aind_dv2nd_inj, 4.3)
        self.assertEqual(
            mapper.aind_inj2_coordinates_reference,
            CoordinateSystemLibrary.BREGMA_ARI,
        )
        self.assertEqual(mapper.aind_inj2_vol, 500.0)

    def test_map_second_injection_coordinate_system(self):
        """Test second injection coordinate system mapping for all cases"""
        # Case 1: LAMBDA_ARI
        test_data = deepcopy(self.injection_data)
        test_data["AP2ndInj"] = "Lambda -3.05"
        test_data["ML2ndInj"] = "-0.6"
        test_data["DV2ndInj"] = "4.3"

        nsb_model = NSB2019List.model_validate(test_data)
        mapper = MappedNSBList(nsb=nsb_model)

        coord_sys = mapper.aind_inj2_coordinates_reference
        self.assertIsNotNone(coord_sys)
        self.assertEqual(coord_sys.name, "LAMBDA_ARI")
        self.assertEqual(coord_sys.origin, Origin.LAMBDA)

        # Case 2: BREGMA_ARI
        test_data["AP2ndInj"] = "-3.05"
        test_data["DV2ndInj"] = None

        nsb_model = NSB2019List.model_validate(test_data)
        mapper = MappedNSBList(nsb=nsb_model)

        self.assertEqual(
            mapper.aind_inj2_coordinates_reference,
            CoordinateSystemLibrary.BREGMA_ARI,
        )

        # Case 3: BREGMA_ARI
        test_data["DV2ndInj"] = "4.3"

        nsb_model = NSB2019List.model_validate(test_data)
        mapper = MappedNSBList(nsb=nsb_model)

        self.assertEqual(
            mapper.aind_inj2_coordinates_reference,
            CoordinateSystemLibrary.BREGMA_ARI,
        )

        # Case 4: None
        test_data["AP2ndInj"] = None
        test_data["ML2ndInj"] = None

        nsb_model = NSB2019List.model_validate(test_data)
        mapper = MappedNSBList(nsb=nsb_model)

        self.assertIsNone(mapper.aind_inj2_coordinates_reference)

    def test_map_second_injection_procedure(self):
        """Test creation of second BrainInjection procedure"""
        test_data = deepcopy(self.injection_data)
        test_data["AP2ndInj"] = "-3.05"
        test_data["ML2ndInj"] = "-0.6"
        test_data["Inj2Type"] = "Iontophoresis"
        test_data["Inj2Vol"] = "500"
        test_data["Inj2LenghtofTime"] = "4min"
        test_data["Inj2Current"] = "5 uA"
        test_data["Inj2AlternatingTime"] = "7/7"

        nsb_model = NSB2019List.model_validate(test_data)
        mapper = MappedNSBList(nsb=nsb_model)

        injection = mapper.get_second_injection_procedure()
        self.assertIsInstance(injection, BrainInjection)
        self.assertEqual(injection.object_type, "Brain injection")
        self.assertTrue(mapper.has_second_injection_procedure)

    def test_map_second_nanoject_injection(self):
        """Test second injection with Nanoject type"""
        test_data = deepcopy(self.injection_data)
        test_data["AP2ndInj"] = "-3.05"
        test_data["ML2ndInj"] = "-0.6"
        test_data["DV2ndInj"] = "4.3"
        test_data["Inj2Type"] = "Nanoject (Pressure)"
        test_data["Inj2Vol"] = "500"
        test_data["Inj2LenghtofTime"] = "4min"

        nsb_model = NSB2019List.model_validate(test_data)
        mapper = MappedNSBList(nsb=nsb_model)
        dynamics = mapper.aind_inj2_dynamics

        self.assertEqual(mapper.aind_inj2_type, InjectionType.NANOJECT)
        self.assertEqual(mapper.aind_inj2_vol, 500.0)
        self.assertEqual(mapper.aind_inj2_lenghtof_time, 4.0)
        self.assertEqual(dynamics.volume, 500.0)

    def test_map_second_injection_dynamics_with_validation_error(self):
        """Test second injection dynamics fallback to model_construct"""
        test_data = deepcopy(self.injection_data)
        test_data["AP2ndInj"] = "-3.05"
        test_data["ML2ndInj"] = "-0.6"
        test_data["Inj2Type"] = "Iontophoresis"
        test_data["Inj2Current"] = "invalid_current"
        test_data["Inj2LenghtofTime"] = "4min"
        test_data["Inj2AlternatingTime"] = "7/7"

        nsb_model = NSB2019List.model_validate(test_data)
        mapper = MappedNSBList(nsb=nsb_model)

        dynamics = mapper.aind_inj2_dynamics
        self.assertIsNotNone(dynamics)
        self.assertEqual(dynamics.profile, InjectionProfile.BOLUS)

    def test_map_coordinate_system_without_dv(self):
        """Test coordinate system mapping when DV is missing"""
        test_data = {
            "FileSystemObjectType": 0,
            "Id": 1,
            "AP2ndInj": "1.0",
            "ML2ndInj": "2.0",
        }
        nsb_model = NSB2019List.model_validate(test_data)
        mapper = MappedNSBList(nsb=nsb_model)

        self.assertEqual(
            mapper.aind_inj2_coordinates_reference,
            CoordinateSystemLibrary.BREGMA_ARI,
        )


class TestNSB2019FiberImplantMapping(TestCase):
    """Tests fiber implant/probe implant mapping"""

    @classmethod
    def setUpClass(cls):
        """Create test data once for all tests"""
        cls.fiber_data = {
            "FileSystemObjectType": 0,
            "Id": 5554,
            "Procedure": "HP+Injection+Optic Fiber Implant",
            "FiberImplant1": True,
            "FiberImplant1DV": "4.2",
            "FiberImplant2": True,
            "FiberImplant2DV": "4.2",
            "Virus_x0020_A_x002f_P": "-1.6",
            "Virus_x0020_M_x002f_L": "-3.3",
            "Inj1Angle_v2": "0",
            "Inj2Angle_v2": "90",
            "Date_x0020_of_x0020_Surgery": "2022-12-06T08:00:00Z",
            "IACUC_x0020_Protocol_x0020__x002": "2115",
            "SurgeryStatus": "Ready for Feedback",
        }
        cls.nsb_model = NSB2019List.model_validate(cls.fiber_data)
        cls.mapper = MappedNSBList(nsb=cls.nsb_model)

    def test_map_fiber_implant_flags(self):
        """Test fiber implant presence flags"""
        self.assertTrue(self.mapper.aind_fiber_implant1)
        self.assertTrue(self.mapper.aind_fiber_implant2)

    def test_map_fiber_implant_depths(self):
        """Test fiber implant depth mapping"""
        self.assertEqual(self.mapper.aind_fiber_implant1_dv, 4.2)
        self.assertEqual(self.mapper.aind_fiber_implant2_dv, 4.2)

    def test_has_fiber_implant_procedure(self):
        """Test detection of fiber implant procedure"""
        self.assertTrue(self.mapper.has_fiber_implant_procedure)

    def test_map_fiber_implant_procedures(self):
        """Test creation of ProbeImplant procedures"""
        with (
            pytest.warns(UserWarning, match="Pydantic serializer warnings"),
        ):
            fiber_implants = self.mapper.get_fiber_implants()
            self.assertIsInstance(fiber_implants, list)
            self.assertEqual(len(fiber_implants), 2)
            for implant in fiber_implants:
                self.assertIsInstance(implant, ProbeImplant)
                self.assertIsInstance(implant.implanted_device, FiberProbe)
                self.assertIsInstance(implant.device_config, ProbeConfig)
                self.assertIsInstance(implant.device_config.transform, list)
                local_cs = implant.device_config.local_coordinate_system
                self.assertEqual(local_cs.name, "FIBER_PROBE_RSA")
                self.assertEqual(len(local_cs.axes), 3)
                self.assertEqual(
                    implant.device_config.transform[-1],
                    Translation(
                        translation=[0, -4.2, 0],
                        reference_coordinate_system=(
                            ReferenceCoordinateSystem.LOCAL
                        ),
                    ),
                )
            self.assertEqual(
                fiber_implants[0].implanted_device.name, "Probe A"
            )
            self.assertEqual(
                fiber_implants[1].implanted_device.name, "Probe B"
            )


class TestNSB2019SurgeryIntegration(TestCase):
    """Tests complete Surgery object creation"""

    @classmethod
    def setUpClass(cls):
        """Create comprehensive test data"""
        cls.full_surgery_data = {
            "FileSystemObjectType": 0,
            "Id": 5554,
            "Date_x0020_of_x0020_Surgery": "2022-12-06T08:00:00Z",
            "Weight_x0020_before_x0020_Surger": "19.1",
            "Weight_x0020_after_x0020_Surgery": "19.2",
            "HpWorkStation": "SWS 3",
            "IACUC_x0020_Protocol_x0020__x002": "2115",
            "HeadpostType": "AI Straight Headbar",
            "CraniotomyType": "Visual Cortex 5mm",
            "Procedure": "HP+Injection+Optic Fiber Implant",
            "Virus_x0020_A_x002f_P": "-1.6",
            "Virus_x0020_M_x002f_L": "-3.3",
            "Virus_x0020_D_x002f_V": "4.3",
            "Virus_x0020_Hemisphere": "Left",
            "Inj1Type": "Nanoject (Pressure)",
            "Inj1Vol": "400",
            "Inj1LenghtofTime": "5min",
            "Date1stInjection": "2022-12-06T08:00:00Z",
            "FirstInjectionWeightBefor": "19.1",
            "FirstInjectionWeightAfter": "19.2",
            "FirstInjectionIsoDuration": "1 hour",
            "FiberImplant1": True,
            "FiberImplant1DV": "4.2",
            "Breg2Lamb": "4",
            "HPIsoLevel": "1.5",
            "AuthorId": 187,
            "Round1InjIsolevel": None,
            "Round2InjIsolevel": None,
            "SurgeryStatus": "Ready for Feedback",
        }
        cls.nsb_model = NSB2019List.model_validate(cls.full_surgery_data)
        cls.mapper = MappedNSBList(nsb=cls.nsb_model)
        with (
            pytest.warns(UserWarning, match="Pydantic serializer warnings"),
        ):
            cls.surgeries = cls.mapper.get_surgeries()

    def test_get_surgeries_basic_structure(self):
        """Test basic surgery creation"""
        self.assertIsInstance(self.surgeries, list)
        self.assertGreater(len(self.surgeries), 0)
        self.assertFalse(self.mapper.has_unknown_surgery)

        for surgery in self.surgeries:
            self.assertIsInstance(surgery, Surgery)
            self.assertIsNotNone(surgery.experimenters)
            self.assertEqual(surgery.experimenters[0], "NSB-187")

    def test_has_unknown_surgery_edge_case(self):
        """Test unknown surgery detection for edge case"""
        test_data = {
            "FileSystemObjectType": 0,
            "Id": 1,
        }
        nsb_model = NSB2019List.model_validate(test_data)
        mapper = MappedNSBList(nsb=nsb_model)

        self.assertFalse(mapper.has_unknown_surgery)

    def test_get_surgeries_with_multiple_procedures(self):
        """Test surgery with multiple procedures"""
        combined_surgery = next(
            (
                s
                for s in self.surgeries
                if any(isinstance(p, Headframe) for p in s.procedures)
                and any(isinstance(p, ProbeImplant) for p in s.procedures)
            ),
            None,
        )
        self.assertIsNotNone(combined_surgery)
        self.assertIsNotNone(combined_surgery.anaesthesia)
        self.assertEqual(
            combined_surgery.anaesthesia.anaesthetic_type, "isoflurane"
        )

    def test_get_surgeries_with_injection(self):
        """Test surgery with injection procedure"""
        injection_surgery = next(
            (
                s
                for s in self.surgeries
                if any(isinstance(p, BrainInjection) for p in s.procedures)
            ),
            None,
        )

        self.assertIsNotNone(injection_surgery)
        self.assertIsNotNone(injection_surgery.start_date)
        self.assertIsNotNone(injection_surgery.measured_coordinates)

    def test_get_surgeries_with_validation_error(self):
        """Test surgery creation when validation error occurs"""

        test_data = deepcopy(self.full_surgery_data)
        test_data["Date1stInjection"] = None
        test_data["Virus_x0020_A_x002f_P"] = "-1.6"
        test_data["Virus_x0020_M_x002f_L"] = "-3.3"
        test_data["Virus_x0020_D_x002f_V"] = "4.3"
        test_data["Inj1Type"] = "Nanoject (Pressure)"
        test_data["Inj1Vol"] = "400"
        test_data["Inj1LenghtofTime"] = "5min"

        nsb_model = NSB2019List.model_validate(test_data)
        mapper = MappedNSBList(nsb=nsb_model)
        with (
            pytest.warns(UserWarning, match="Pydantic serializer warnings"),
        ):
            surgeries = mapper.get_surgeries()
            injection_surgery = next(
                (
                    s
                    for s in surgeries
                    if any(isinstance(p, BrainInjection) for p in s.procedures)
                ),
                None,
            )

            self.assertIsNotNone(injection_surgery)
            self.assertIsInstance(injection_surgery, Surgery)
            self.assertIsNone(
                injection_surgery.start_date
            )  # Should be None due to missing date
        self.assertEqual(len(injection_surgery.procedures), 1)
        self.assertIsInstance(injection_surgery.procedures[0], BrainInjection)

    def test_get_surgeries_with_craniotomy(self):
        """Test surgery with craniotomy procedure"""
        test_data = deepcopy(self.full_surgery_data)
        test_data["Procedure"] = "HP+C CAM"
        test_data["HPDurotomy"] = "No"
        nsb_model = NSB2019List.model_validate(test_data)
        mapper = MappedNSBList(nsb=nsb_model)
        surgeries = mapper.get_surgeries()
        craniotomy = next(
            (p for p in surgeries[0].procedures if isinstance(p, Craniotomy)),
            None,
        )
        self.assertIsNotNone(craniotomy)
        self.assertEqual(craniotomy.craniotomy_type, CraniotomyType.CIRCLE)
        self.assertEqual(craniotomy.size, 5.0)

    def test_procedure_flags(self):
        """Test procedure presence flags"""
        self.assertTrue(self.mapper.has_injection_procedure)
        self.assertFalse(self.mapper.has_craniotomy_procedure)
        self.assertTrue(self.mapper.has_head_frame_procedure)
        self.assertTrue(self.mapper.has_fiber_implant_procedure)

    def test_unknown_surgery_handling(self):
        """Test handling of unknown surgery"""
        nsb_data = {
            "FileSystemObjectType": 0,
            "Id": 1,
            "Date_x0020_of_x0020_Surgery": "2022-12-06T08:00:00Z",
            "SurgeryStatus": "Ready for Feedback",
        }
        nsb_model = NSB2019List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)

        self.assertTrue(mapper.has_unknown_surgery)
        surgeries = mapper.get_surgeries()
        self.assertEqual(len(surgeries), 1)

    def test_get_surgeries_with_second_injection_valid(self):
        """Test surgery creation with valid second injection"""
        test_data = deepcopy(self.full_surgery_data)
        # Add second injection data
        test_data["AP2ndInj"] = "-3.05"
        test_data["ML2ndInj"] = "-0.6"
        test_data["DV2ndInj"] = "4.3"
        test_data["Hemisphere2ndInj"] = "Left"
        test_data["Inj2Type"] = "Nanoject (Pressure)"
        test_data["Inj2Vol"] = "500"
        test_data["Inj2LenghtofTime"] = "4min"
        test_data["Date2ndInjection"] = "2022-12-07T08:00:00Z"
        test_data["SecondInjectionWeightBefore"] = "19.2"
        test_data["SecondInjectionWeightAfter"] = "19.3"
        test_data["SecondInjectionIsoDuration"] = "1 hour"
        test_data["WorkStation2ndInjection"] = "SWS 4"
        test_data["Round2InjIsolevel"] = "1.50"

        nsb_model = NSB2019List.model_validate(test_data)
        mapper = MappedNSBList(nsb=nsb_model)
        with (
            pytest.warns(UserWarning, match="Pydantic serializer warnings"),
        ):
            surgeries = mapper.get_surgeries()
            second_injection_surgery = surgeries[2]
            injection = second_injection_surgery.procedures[0]

            self.assertEqual(len(surgeries), 3)
            self.assertIsInstance(second_injection_surgery, Surgery)
            self.assertEqual(len(second_injection_surgery.procedures), 1)
            self.assertIsInstance(
                second_injection_surgery.procedures[0], BrainInjection
            )
            self.assertEqual(
                str(second_injection_surgery.start_date), "2022-12-07"
            )
            self.assertEqual(
                second_injection_surgery.animal_weight_prior, 19.2
            )
            self.assertEqual(second_injection_surgery.animal_weight_post, 19.3)
            self.assertEqual(second_injection_surgery.workstation_id, "SWS 4")
            self.assertIsNotNone(second_injection_surgery.anaesthesia)
            self.assertEqual(
                second_injection_surgery.anaesthesia.anaesthetic_type,
                "isoflurane",
            )
            self.assertEqual(
                second_injection_surgery.anaesthesia.duration, 60.0
            )
            self.assertEqual(second_injection_surgery.anaesthesia.level, 1.5)
            self.assertIsNotNone(second_injection_surgery.measured_coordinates)
            self.assertIn(
                Origin.BREGMA, second_injection_surgery.measured_coordinates
            )
            self.assertEqual(
                second_injection_surgery.global_coordinate_system,
                CoordinateSystemLibrary.BREGMA_ARI,
            )
            self.assertEqual(len(injection.dynamics), 1)
            self.assertEqual(injection.dynamics[0].volume, 500.0)
            self.assertEqual(injection.dynamics[0].volume_unit, VolumeUnit.NL)
            self.assertEqual(injection.dynamics[0].duration, 4.0)

    def test_get_surgeries_with_second_injection_validation_error(self):
        """Test second injection surgery creation with validation error"""
        test_data = deepcopy(self.full_surgery_data)
        test_data["AP2ndInj"] = "-3.05"
        test_data["ML2ndInj"] = "-0.6"
        test_data["DV2ndInj"] = "4.3"
        test_data["Inj2Type"] = "Iontophoresis"
        test_data["Inj2Vol"] = "500"
        test_data["Inj2LenghtofTime"] = "4min"
        test_data["Inj2Current"] = "5 uA"
        test_data["Inj2AlternatingTime"] = "7/7"
        test_data["Date2ndInjection"] = None
        test_data["SecondInjectionWeightBefore"] = "19.2"
        test_data["SecondInjectionWeightAfter"] = "19.3"
        test_data["SecondInjectionIsoDuration"] = "45min"
        test_data["WorkStation2ndInjection"] = "SWS 4"

        nsb_model = NSB2019List.model_validate(test_data)
        mapper = MappedNSBList(nsb=nsb_model)
        with (
            pytest.warns(UserWarning, match="Pydantic serializer warnings"),
        ):
            surgeries = mapper.get_surgeries()

            self.assertEqual(len(surgeries), 3)
            second_injection_surgery = surgeries[2]

            self.assertIsInstance(second_injection_surgery, Surgery)
            self.assertIsNone(second_injection_surgery.start_date)
            self.assertEqual(len(second_injection_surgery.procedures), 1)
            self.assertIsInstance(
                second_injection_surgery.procedures[0], BrainInjection
            )
            self.assertEqual(
                second_injection_surgery.animal_weight_prior, 19.2
            )
            self.assertEqual(second_injection_surgery.animal_weight_post, 19.3)
            self.assertEqual(second_injection_surgery.workstation_id, "SWS 4")

    def test_get_surgeries_no_surgery_status(self):
        """Test get_surgeries when surgery status is NO_SURGERY"""
        nsb_data = deepcopy(self.full_surgery_data)
        nsb_data["SurgeryStatus"] = "No Surgery"
        nsb_model = NSB2019List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)
        surgeries = mapper.get_surgeries()
        self.assertEqual(len(surgeries), 0)

    def test_get_surgeries_none_surgery_status(self):
        """Test get_surgeries when surgery status is None"""
        nsb_data = deepcopy(self.full_surgery_data)
        nsb_data["SurgeryStatus"] = None
        nsb_model = NSB2019List.model_validate(nsb_data)
        mapper = MappedNSBList(nsb=nsb_model)
        surgeries = mapper.get_surgeries()
        self.assertEqual(len(surgeries), 0)


class TestNSB2019CoordinateMapping(TestCase):
    """Tests coordinate and transform mapping"""

    def test_map_measured_coordinates_bregma(self):
        """Test measured coordinates with BREGMA"""
        coords = MappedNSBList.get_measured_coordinates(
            b2l_dist=4.5, coordinate_system_name="BREGMA_ARI"
        )
        self.assertIsNotNone(coords)
        from aind_data_schema_models.coordinates import Origin

        self.assertIn(Origin.BREGMA, coords)

    def test_map_measured_coordinates_lambda(self):
        """Test measured coordinates with LAMBDA"""
        coords = MappedNSBList.get_measured_coordinates(
            b2l_dist=4.5, coordinate_system_name="LAMBDA_ARI"
        )
        self.assertIsNotNone(coords)
        from aind_data_schema_models.coordinates import Origin

        self.assertIn(Origin.LAMBDA, coords)

    def test_map_measured_coordinates_none(self):
        """Test measured coordinates with None"""
        coords = MappedNSBList.get_measured_coordinates(
            b2l_dist=None, coordinate_system_name=None
        )
        self.assertIsNone(coords)

    def test_map_transform_without_depth(self):
        """Test transform creation without depth"""
        transform = MappedNSBList._get_transform(
            angle=10.0,
            ml=2.0,
            ap=1.5,
            depth=None,
        )
        self.assertIsInstance(transform, list)
        self.assertEqual(len(transform), 2)

    def test_map_transform_with_depth(self):
        """Test transform creation with depth"""
        transform = MappedNSBList._get_transform(
            angle=10.0,
            ml=2.0,
            ap=1.5,
            depth=3.0,
        )
        self.assertEqual(
            transform,
            [
                Translation(translation=[1.5, 2.0, 0]),
                Rotation(angles=[10.0, 0, 0], angles_unit=AngleUnit.DEG),
                Translation(
                    translation=[0, 0, 3.0],
                    reference_coordinate_system=(
                        ReferenceCoordinateSystem.LOCAL
                    ),
                ),
            ],
        )

    def test_map_transform_with_depth_along_probe(self):
        """Test a probe's depth runs down its -Y axis"""
        transform = MappedNSBList._get_transform(
            angle=None, ml=2.0, ap=1.5, depth=3.0, along_probe=True
        )
        self.assertEqual(
            transform,
            [
                Translation(translation=[1.5, 2.0, 0]),
                Translation(
                    translation=[0, -3.0, 0],
                    reference_coordinate_system=(
                        ReferenceCoordinateSystem.LOCAL
                    ),
                ),
            ],
        )

    def test_map_transform_missing_angle(self):
        """Test no Rotation is added when angle is None"""
        for depth, expected_len in [(None, 1), (3.0, 2)]:
            with self.subTest(depth=depth):
                transform = MappedNSBList._get_transform(
                    angle=None, ml=2.0, ap=1.5, depth=depth
                )
                self.assertEqual(len(transform), expected_len)
                self.assertTrue(
                    all(t.object_type == "Translation" for t in transform)
                )

    def test_map_transform_zero_angle(self):
        """Test an explicit 0 angle still produces a Rotation"""
        transform = MappedNSBList._get_transform(
            angle=0, ml=2.0, ap=1.5, depth=None
        )
        self.assertEqual(len(transform), 2)
        self.assertEqual(transform[1].angles, [0, 0, 0])


class TestNSB2019StringParsers(TestCase):
    """Tests text field parsers in NSB2019Mapping class."""

    @classmethod
    def setUpClass(cls):
        """Load string‐entry examples and build a blank mapper."""
        with open(TEST_EXAMPLES, encoding="utf-8") as f:
            cls.string_entries = json.load(f)
        cls.blank_model = MappedNSBList(nsb=NSB2019List.model_construct())

    def _test_parser(self, keys: List[str], parser: Callable) -> None:
        """Run a list of example keys through one of the _parse_* methods."""
        for field in keys:
            entries = self.string_entries[field]["unique_entries"]
            for raw_input, expected in entries.items():
                # Parser now returns float, so expected should be float
                actual = parser(raw_input)
                self.assertEqual(expected, actual, f"{field}: {raw_input!r}")
        self.assertIsNone(parser(None))

    def test_ap_parser(self):
        """Tests parsing of AP values"""
        ap_keys = ["AP2ndInj", "HP_x0020_A_x002f_P", "Virus_x0020_A_x002f_P"]
        self._test_parser(ap_keys, self.blank_model._parse_ap_str)

    def test_dv_parser(self):
        """Tests parsing of DV values"""
        dv_keys = [
            "DV2ndInj",
            "FiberImplant1DV",
            "FiberImplant2DV",
            "Virus_x0020_D_x002f_V",
        ]
        self._test_parser(dv_keys, self.blank_model._parse_dv_str)

    def test_iso_dur_parser(self):
        """Tests parsing of Iso Duration values"""
        iso_keys = ["FirstInjectionIsoDuration", "SecondInjectionIsoDuration"]
        self._test_parser(iso_keys, self.blank_model._parse_iso_dur_str)

    def test_weight_parser(self):
        """Tests parsing of weight values"""
        w_keys = [
            "FirstInjectionWeightAfter",
            "FirstInjectionWeightBefor",
            "Touch_x0020_Up_x0020_Weight_x002",
            "Weight_x0020_after_x0020_Surgery",
            "Weight_x0020_before_x0020_Surger",
            "SecondInjectionWeightAfter",
            "SecondInjectionWeightBefore",
        ]
        self._test_parser(w_keys, self.blank_model._parse_weight_str)

    def test_ml_parser(self):
        """Tests parsing of ml values"""
        ml_keys = ["ML2ndInj", "HP_x0020_M_x002f_L", "Virus_x0020_M_x002f_L"]
        self._test_parser(ml_keys, self.blank_model._parse_ml_str)

    def test_alt_time_parser(self):
        """Tests parsing of alternating time values"""
        at_keys = ["Inj1AlternatingTime", "Inj2AlternatingTime"]
        self._test_parser(at_keys, self.blank_model._parse_alt_time_str)

    def test_angle_parser(self):
        """Tests parsing of angle values"""
        an_keys = ["Inj1Angle_v2", "Inj2Angle_v2"]
        self._test_parser(an_keys, self.blank_model._parse_angle_str)

    def test_current_parser(self):
        """Tests parsing of current values"""
        c_keys = ["Inj1Current", "Inj2Current"]
        self._test_parser(c_keys, self.blank_model._parse_current_str)

    def test_length_of_time_parser(self):
        """Tests parsing of length of time values"""
        lt_keys = ["Inj1LenghtofTime", "Inj2LenghtofTime"]
        self._test_parser(lt_keys, self.blank_model._parse_length_of_time_str)

    def test_volume_parser(self):
        """Tests parsing of volume values"""
        v_keys = ["Inj1Vol", "Inj2Vol", "inj1volperdepth", "inj2volperdepth"]
        self._test_parser(v_keys, self.blank_model._parse_inj_vol_str)


if __name__ == "__main__":
    unittest_main()
