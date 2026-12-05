"""Maps information to aind-data-schema Procedures model."""

import logging
from decimal import Decimal
from enum import Enum
from typing import List, Optional, Union

from aind_data_schema.core.procedures import (
    Craniotomy,
    Injection,
    IontophoresisInjection,
    NanojectInjection,
    Perfusion,
    Procedures,
    ProtectiveMaterial,
    RetroOrbitalInjection,
    Surgery,
    ViralMaterial,
    WaterRestriction,
)
from aind_dataverse_service_async_client.models import (
    HistologyModel,
    WaterRestrictionModel,
)
from aind_labtracks_service_async_client.models import Task as LabTracksTask
from aind_sharepoint_service_async_client.models import (
    Las2020List,
    NSB2019List,
    NSB2023List,
)
from aind_smartsheet_service_async_client.models import PerfusionsModel
from pydantic import ValidationError

from aind_metadata_service_server.mappers.las2020 import (
    MappedLASList as MappedLAS2020,
)
from aind_metadata_service_server.mappers.nsb2019 import (
    MappedNSBList as MappedNSB2019,
)
from aind_metadata_service_server.mappers.nsb2023 import (
    MappedNSBList as MappedNSB2023,
)
from aind_metadata_service_server.mappers.perfusion import PerfusionMapper
from aind_metadata_service_server.mappers.specimen_procedures import (
    SpecimenProcedureMapper,
)
from aind_metadata_service_server.mappers.utils import (
    validate_or_construct,
)


class LabTracksTaskStatuses(Enum):
    """LabTracks Task Status Options"""

    FINISHED = "F"
    SCHEDULED = "S"
    CANCELLED = "C"
    DELETED = "D"
    ACCEPTED = "A"
    DECLINED = "L"


class LabTracksProcedures(Enum):
    """Keywords for LabTracks procedures"""

    PERFUSION = "Perfusion"
    RO_INJECTION = "RO Injection"


class ProtocolNames(Enum):
    """Enum of Protocol Names in Smartsheet"""

    IMMUNOLABELING = "Immunolabeling of a Whole Mouse Brain"
    DELIPIDATION = (
        "Tetrahydrofuran and Dichloromethane Delipidation of a"
        " Whole Mouse Brain"
    )
    SBIP_DELIPADATION = "Aqueous (SBiP) Delipidation of a Whole Mouse Brain"
    GELATIN_PREVIOUS = (
        "Whole Mouse Brain Delipidation, Immunolabeling,"
        " and Expansion Microscopy"
    )
    INJECTION_NANOJECT = "Injection of Viral Tracers by Nanoject V.4"
    INJECTION_IONTOPHORESIS = (
        "Stereotaxic Surgery for Delivery of Tracers by Iontophoresis V.3"
    )
    PERFUSION = "Mouse Cardiac Perfusion Fixation and Brain Collection V.5"
    SMARTSPIM_IMAGING = "Imaging cleared mouse brains on SmartSPIM"
    SMARTSPIM_SETUP = "SmartSPIM setup and alignment"
    SURGERY = "General Set-Up and Take-Down for Rodent Neurosurgery"
    PROTOCOL_COLLECTION = (
        "Protocol Collection: Perfusing, Sectioning, IHC,"
        " Mounting and Coverslipping Mouse Brain Specimens"
    )
    SECTIONING = "Sectioning Mouse Brain with Sliding Microtome"
    MOUNTING_COVERSLIPPING = "Mounting and Coverslipping Mouse Brain Sections"
    IHC_SECTIONS = "Immunohistochemistry (IHC) Staining Mouse Brain Sections"
    DAPI_STAINING = "DAPI Staining Mouse Brain Sections"
    DURAGEL_APPLICATION = (
        "Duragel application for acute electrophysiological recordings"
    )


class ProceduresMapper:
    """Class to handle mapping of procedures data."""

    def __init__(
        self,
        labtracks_tasks: List[LabTracksTask] = [],
        nsb_2019: List[NSB2019List] = [],
        nsb_2023: List[NSB2023List] = [],
        nsb_present: List[NSB2023List] = [],
        las_2020: List[Las2020List] = [],
        smartsheet_perfusion: List[PerfusionsModel] = [],
        dataverse_water_restriction: List[WaterRestrictionModel] = [],
        dataverse_histology: List[HistologyModel] = [],
    ):
        """
        Class constructor.
        Parameters
        ----------
        labtracks_tasks :  List[LabTracksTask]
        """
        self.labtracks_tasks = labtracks_tasks
        self.nsb_2019 = nsb_2019
        self.nsb_2023 = nsb_2023
        self.nsb_present = nsb_present
        self.las_2020 = las_2020
        self.smartsheet_perfusion = smartsheet_perfusion
        self.dataverse_water_restriction = dataverse_water_restriction
        self.dataverse_histology = dataverse_histology

    def _map_dataverse_to_aind_water_restrictions(
        self,
    ) -> List[WaterRestriction]:
        """Maps response from dataverse into WaterRestriction models"""
        self.dataverse_water_restriction.sort(key=lambda x: x.change_date_time)
        record_list = []
        current_record = None
        for record in self.dataverse_water_restriction:
            baseline_weight = (
                None
                if record.baseline_weight is None
                else float(Decimal(record.baseline_weight))
            )
            protocol_id = record.protocol_id
            target_fraction_weight = (
                None
                if record.targeted_weight_percentage is None
                else int(Decimal(record.targeted_weight_percentage) * 100)
            )
            minimum_water_per_day = Decimal("1.0")
            change_date = (
                None
                if record.change_date_time is None
                else record.change_date_time.date()
            )
            if (
                record.new_value == "active water restriction"
                and current_record is None
            ):
                current_record = {
                    "iacuc_protocol": protocol_id,
                    "baseline_weight": baseline_weight,
                    "target_fraction_weight": target_fraction_weight,
                    "minimum_water_per_day": minimum_water_per_day,
                    "start_date": change_date,
                    "end_date": None,
                }
            elif (
                record.new_value == "active water restriction"
                and current_record is not None
            ):
                record_list.append(current_record)
                current_record = {
                    "iacuc_protocol": protocol_id,
                    "baseline_weight": baseline_weight,
                    "target_fraction_weight": target_fraction_weight,
                    "minimum_water_per_day": minimum_water_per_day,
                    "start_date": change_date,
                    "end_date": None,
                }
            elif (
                record.old_value == "active water restriction"
                and current_record is None
            ):
                current_record = {
                    "iacuc_protocol": protocol_id,
                    "baseline_weight": baseline_weight,
                    "target_fraction_weight": target_fraction_weight,
                    "minimum_water_per_day": minimum_water_per_day,
                    "start_date": None,
                    "end_date": change_date,
                }
                record_list.append(current_record)
                current_record = None
            else:
                current_record["end_date"] = change_date
                record_list.append(current_record)
                current_record = None
        if current_record is not None:
            record_list.append(current_record)
        water_restrictions = []
        for data in record_list:
            try:
                wr = WaterRestriction.model_validate(data)
            except ValidationError:
                wr = WaterRestriction.model_construct(**data)
            water_restrictions.append(wr)
        return water_restrictions

    @staticmethod
    def _map_labtracks_task_to_aind_surgery(
        task: LabTracksTask,
    ) -> Union[Surgery, None]:
        """
        Helper method to map a single LabTracksTask to a Surgery object.

        Parameters
        ----------
        task : LabTracksTask
            The task to map to a Surgery object

        Returns
        -------
        Union[Surgery, None]
            A mapped Surgery object or None if not applicable
        """
        start_date = task.date_start
        if start_date:
            start_date = start_date.date()

        end_date = task.date_end
        if end_date:
            end_date = end_date.date()

        experimenter_full_name = (
            str(task.investigator_id) if task.investigator_id else None
        )
        iacuc_protocol = (
            str(task.protocol_number) if task.protocol_number else None
        )
        type_name = task.type_name
        task_status = task.task_status

        if not (
            type_name and task_status == LabTracksTaskStatuses.FINISHED.value
        ):
            return None

        if LabTracksProcedures.PERFUSION.value.lower() in type_name.lower():
            output_specimen_ids = (
                {str(task.task_object)} if task.task_object else set()
            )

            return validate_or_construct(
                Surgery,
                start_date=start_date,
                experimenter_full_name=experimenter_full_name,
                iacuc_protocol=iacuc_protocol,
                animal_weight_prior=None,
                animal_weight_post=None,
                anaesthesia=None,
                notes=None,
                procedures=[
                    validate_or_construct(
                        Perfusion, output_specimen_ids=output_specimen_ids
                    )
                ],
            )

        elif (
            LabTracksProcedures.RO_INJECTION.value.lower() in type_name.lower()
        ):
            return validate_or_construct(
                Surgery,
                start_date=start_date,
                experimenter_full_name=experimenter_full_name,
                iacuc_protocol=iacuc_protocol,
                animal_weight_prior=None,
                animal_weight_post=None,
                anaesthesia=None,
                notes=None,
                procedures=[
                    validate_or_construct(
                        RetroOrbitalInjection,
                        injection_volume=None,
                        injection_eye=None,
                    )
                ],
            )

        return None

    @staticmethod
    def map_sharepoint_response_to_aind_surgeries(
        response: List, mapper_cls: type, subject_id: Optional[str] = None
    ) -> List[Surgery]:
        """
        Generic method to map SharePoint data to Surgery objects
        using the provided mapper class.

        Parameters
        ----------
        response : List
            List of SharePoint model objects to map
        mapper_cls : Type
            The mapper class to use for mapping
        subject_id : Optional[str]
            Subject ID required for LAS2020 mapping

        Returns
        -------
        List[Surgery]
            A list of mapped Surgery objects
        """
        surgeries = []
        for item in response:
            mapped_model = mapper_cls(item)
            if isinstance(mapped_model, MappedLAS2020):
                procedure = mapped_model.get_surgery(subject_id)
                procedures = [procedure] if procedure else []
            else:
                procedures = mapped_model.get_surgeries()
            surgeries.extend(procedures)

        return surgeries

    def map_responses_to_aind_procedures(
        self, subject_id: str
    ) -> Union[Procedures, None]:
        """
        Maps all data sources to a complete Procedures model.

        Parameters
        ----------
        subject_id : str
            The subject ID for the procedures

        Returns
        -------
        Procedures
            Complete procedures model with all surgeries
        """
        subject_procedures = []
        specimen_procedures = []
        if self.labtracks_tasks:
            labtracks_surgeries = [
                self._map_labtracks_task_to_aind_surgery(task)
                for task in self.labtracks_tasks
                if self._map_labtracks_task_to_aind_surgery(task) is not None
            ]
            subject_procedures.extend(labtracks_surgeries)
            logging.info(
                f"Found {len(labtracks_surgeries)} surgeries "
                f"from LabTracks for {subject_id}"
            )

        if self.nsb_2019:
            nsb_2019_surgeries = (
                self.map_sharepoint_response_to_aind_surgeries(
                    response=self.nsb_2019,
                    mapper_cls=MappedNSB2019,
                )
            )
            subject_procedures.extend(nsb_2019_surgeries)
            logging.info(
                f"Found {len(nsb_2019_surgeries)} surgeries "
                f"from NSB2019 for {subject_id}"
            )

        if self.nsb_2023:
            nsb_2023_surgeries = (
                self.map_sharepoint_response_to_aind_surgeries(
                    response=self.nsb_2023,
                    mapper_cls=MappedNSB2023,
                )
            )
            subject_procedures.extend(nsb_2023_surgeries)
            logging.info(
                f"Found {len(nsb_2023_surgeries)} surgeries "
                f"from NSB2023 for {subject_id}"
            )

        if self.nsb_present:
            nsb_present_surgeries = (
                self.map_sharepoint_response_to_aind_surgeries(
                    response=self.nsb_present,
                    mapper_cls=MappedNSB2023,
                )
            )
            subject_procedures.extend(nsb_present_surgeries)
            logging.info(
                f"Found {len(nsb_present_surgeries)} surgeries "
                f"from NSB Present for {subject_id}"
            )

        if self.las_2020:
            las_2020_surgeries = (
                self.map_sharepoint_response_to_aind_surgeries(
                    response=self.las_2020,
                    mapper_cls=MappedLAS2020,
                    subject_id=subject_id,
                )
            )
            subject_procedures.extend(las_2020_surgeries)
            logging.info(
                f"Found {len(las_2020_surgeries)} surgeries "
                f"from LAS2020 for {subject_id}"
            )
        if self.smartsheet_perfusion:
            perfusion_mappers = [
                PerfusionMapper(smartsheet_perfusion=smartsheet_perfusion)
                for smartsheet_perfusion in self.smartsheet_perfusion
            ]
            smartsheet_perfusion_procedures = [
                perfusion_mapper.map_to_aind_surgery()
                for perfusion_mapper in perfusion_mappers
            ]
            subject_procedures.extend(smartsheet_perfusion_procedures)
            logging.info(
                f"Found {len(smartsheet_perfusion_procedures)} perfusions "
                f"from Smartsheet for {subject_id}"
            )

        if self.dataverse_water_restriction:
            dv_water_restrictions = (
                self._map_dataverse_to_aind_water_restrictions()
            )
            subject_procedures.extend(dv_water_restrictions)
            logging.info(
                f"Found {len(dv_water_restrictions)} water restrictions "
                f"from Dataverse for {subject_id}"
            )

        if self.dataverse_histology:
            sp_mapper = SpecimenProcedureMapper(
                dataverse_histology=self.dataverse_histology
            )
            dv_specimen_procedures = (
                sp_mapper.map_dataverse_response_to_aind_specimen_procedures()
            )
            specimen_procedures.extend(dv_specimen_procedures)
            logging.info(
                f"Found {len(dv_specimen_procedures)} specimen procedures "
                f"from Dataverse for {subject_id}"
            )

        if not subject_procedures and not specimen_procedures:
            return None
        return Procedures(
            subject_id=subject_id,
            subject_procedures=subject_procedures,
            specimen_procedures=specimen_procedures,
        )

    @staticmethod
    def _get_protocol_name(procedure):
        """Gets protocol name based on procedure type"""
        if isinstance(procedure, NanojectInjection):
            return ProtocolNames.INJECTION_NANOJECT.value
        elif isinstance(procedure, IontophoresisInjection):
            return ProtocolNames.INJECTION_IONTOPHORESIS.value
        elif isinstance(procedure, Perfusion):
            return ProtocolNames.PERFUSION.value
        elif isinstance(procedure, Craniotomy):
            if procedure.protective_material == ProtectiveMaterial.DURAGEL:
                return ProtocolNames.DURAGEL_APPLICATION.value
        else:
            return None

    def get_protocols_list(self, procedures: Procedures) -> list:
        """Creates a list of protocol names from procedures list"""
        protocol_list = []
        for subject_procedure in procedures.subject_procedures:
            if isinstance(subject_procedure, Surgery):
                protocol_list.append(ProtocolNames.SURGERY.value)
            if not hasattr(subject_procedure, "procedures"):
                continue
            for procedure in subject_procedure.procedures:
                protocol_name = self._get_protocol_name(procedure)
                if protocol_name:
                    protocol_list.append(protocol_name)
        return protocol_list

    def integrate_protocols_into_aind_procedures(
        self, procedures: Procedures, protocols_mapping: dict
    ) -> Procedures:
        """
        Merges protocols responses with procedures response.
        protocols_mapping: dict of protocol_name -> ProtocolsModel
        """
        for subject_procedure in procedures.subject_procedures:
            if (
                isinstance(subject_procedure, Surgery)
                and hasattr(subject_procedure, "experimenter_full_name")
                and getattr(subject_procedure, "experimenter_full_name", None)
                and "NSB" in subject_procedure.experimenter_full_name
            ):
                protocol_name = ProtocolNames.SURGERY.value
                protocol_model = protocols_mapping.get(protocol_name)
                if protocol_model and getattr(protocol_model, "doi", None):
                    subject_procedure.protocol_id = protocol_model.doi
            if not hasattr(subject_procedure, "procedures"):
                continue
            for procedure in subject_procedure.procedures:
                protocol_name = self._get_protocol_name(procedure)
                protocol_model = protocols_mapping.get(protocol_name)
                if protocol_model and getattr(protocol_model, "doi", None):
                    procedure.protocol_id = protocol_model.doi
        return procedures

    @staticmethod
    def get_virus_strains(procedures: Procedures) -> List:
        """
        Iterates through procedures response and creates list of
        virus strains.
        Parameters
        ---------
        response : ModelResponse
        """
        viruses = []
        for subject_procedure in procedures.subject_procedures:
            if not hasattr(subject_procedure, "procedures"):
                continue
            for procedure in subject_procedure.procedures:
                if (
                    isinstance(procedure, Injection)
                    and hasattr(procedure, "injection_materials")
                    and isinstance(procedure.injection_materials, list)
                    and procedure.injection_materials
                ):
                    virus_strains = [
                        getattr(material, "name").strip()
                        for material in procedure.injection_materials
                        if getattr(material, "name", None)
                    ]
                    viruses.extend(virus_strains)
        return viruses

    @staticmethod
    def integrate_injection_materials_into_aind_procedures(
        procedures: Procedures, tars_mapping: dict
    ) -> Procedures:
        """
        Updates Procedures with ViralMaterialInformation from tars_mapping.
        tars_mapping: dict of virus_strain -> ViralMaterialInformation
        """
        for subject_procedure in procedures.subject_procedures:
            if not hasattr(subject_procedure, "procedures"):
                continue
            for procedure in subject_procedure.procedures:
                if (
                    isinstance(procedure, Injection)
                    and hasattr(procedure, "injection_materials")
                    and isinstance(procedure.injection_materials, list)
                ):
                    for idx, injection_material in enumerate(
                        procedure.injection_materials
                    ):
                        if isinstance(
                            injection_material, ViralMaterial
                        ) and getattr(injection_material, "name", None):
                            virus_strain = injection_material.name.strip()
                            viral_info = tars_mapping.get(virus_strain)
                            if viral_info:
                                info_dict = viral_info.model_dump()
                                info_dict.pop("stock_titer", None)
                                titer = getattr(
                                    injection_material, "titer", None
                                )
                                if titer is not None:
                                    info_dict["titer"] = titer
                                try:
                                    new_material = (
                                        ViralMaterial.model_validate(info_dict)
                                    )
                                except ValidationError:
                                    # Keep partial TARS data if invalid
                                    new_material = (
                                        ViralMaterial.model_construct(
                                            **info_dict
                                        )
                                    )
                                procedure.injection_materials[idx] = (
                                    new_material
                                )
        return procedures
