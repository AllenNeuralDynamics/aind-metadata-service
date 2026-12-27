"""Maps information to aind-data-schema Procedures model."""

import logging
from collections import defaultdict
from decimal import Decimal
from enum import Enum
from typing import List, Optional, Union

from aind_data_schema.components.injection_procedures import (
    Injection,
    ViralMaterial,
)
from aind_data_schema.components.subject_procedures import (
    Perfusion,
    WaterRestriction,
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
from aind_data_schema_models.specimen_procedure_types import (
    SpecimenProcedureType,
)
from aind_data_schema_models.units import MassUnit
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
from aind_smartsheet_service_async_client.models import (
    ExaSPIMInfo,
    PerfusionsModel,
)
from pydantic import ValidationError

from aind_metadata_service_server.mappers.emapa import get_injection_target
from aind_metadata_service_server.mappers.exaspim_procedures import (
    ExaspimProceduresMapper,
)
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
from aind_metadata_service_server.mappers.procedures_edge_cases import (
    skip_duplicate_nsb_rows,
)
from aind_metadata_service_server.mappers.specimen_procedures import (
    SpecimenProcedureMapper,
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
    SBIP_DELIPIDATION = "Aqueous (SBiP) Delipidation of a Whole Mouse Brain"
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
    GELATION_DIGESTION = "Whole Mouse Brain Gelation and Digestion"
    EXPANSION_MOUNTING = "Expansion and Mounting of Hydrogel Embedded Brain"
    DELIPIDATION_V2 = (
        "Tetrahydrofuran and Dichloromethane Delipidation "
        "of a Whole Mouse Brain V.2"
    )
    SBIP_DELIPIDATION_V2 = (
        "Aqueous (SBiP) Delipidation of a Whole Mouse Brain V.2"
    )


class ProceduresMapper:
    """Class to handle mapping of procedures data."""

    def __init__(
        self,
        labtracks_tasks: List[LabTracksTask] = [],
        las_2020: List[Las2020List] = [],
        nsb_2019: List[NSB2019List] = [],
        nsb_2023: List[NSB2023List] = [],
        nsb_present: List[NSB2023List] = [],
        smartsheet_perfusion: List[PerfusionsModel] = [],
        dataverse_water_restriction: List[WaterRestrictionModel] = [],
        dataverse_histology: List[HistologyModel] = [],
        smartsheet_exaspim: Optional[ExaSPIMInfo] = None,
    ):
        """
        Class constructor.
        Parameters
        ----------
        labtracks_tasks :  List[LabTracksTask]
        smartsheet_exaspim : Any
            ExaSPIM info from Smartsheet (contains mouse_tracker_info,
            sample_tracking_info, imaging_queue_info, qc_sheet_info)
        """
        self.labtracks_tasks = labtracks_tasks
        self.las_2020 = las_2020
        self.nsb_2019 = nsb_2019
        self.nsb_2023 = nsb_2023
        self.nsb_present = nsb_present
        self.smartsheet_perfusion = smartsheet_perfusion
        self.dataverse_water_restriction = dataverse_water_restriction
        self.dataverse_histology = dataverse_histology
        self.smartsheet_exaspim = smartsheet_exaspim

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

            return Surgery.model_construct(
                start_date=start_date,
                experimenters=[experimenter_full_name],
                iacuc_protocol=iacuc_protocol,
                animal_weight_prior=None,
                animal_weight_post=None,
                anaesthesia=None,
                notes=None,
                procedures=[
                    Perfusion.model_construct(
                        output_specimen_ids=list(output_specimen_ids)
                    )
                ],
            )

        elif (
            LabTracksProcedures.RO_INJECTION.value.lower() in type_name.lower()
        ):
            return Surgery.model_construct(
                start_date=start_date,
                experimenters=[experimenter_full_name],
                iacuc_protocol=iacuc_protocol,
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
            )

        return None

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
            weight_unit = MassUnit.G
            minimum_water_per_day = float(1.0)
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
                    "ethics_review_id": protocol_id,
                    "baseline_weight": baseline_weight,
                    "target_fraction_weight": target_fraction_weight,
                    "weight_unit": weight_unit,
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
                    "ethics_review_id": protocol_id,
                    "baseline_weight": baseline_weight,
                    "target_fraction_weight": target_fraction_weight,
                    "weight_unit": weight_unit,
                    "minimum_water_per_day": minimum_water_per_day,
                    "start_date": change_date,
                    "end_date": None,
                }
            elif (
                record.old_value == "active water restriction"
                and current_record is None
            ):
                current_record = {
                    "ethics_review_id": protocol_id,
                    "baseline_weight": baseline_weight,
                    "target_fraction_weight": target_fraction_weight,
                    "weight_unit": weight_unit,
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

    @staticmethod
    def _merge_ro_injections(
        subject_procedures: List,
        labtracks: List[Surgery],
        las_2020: List[Surgery],
        exaspim: List[Surgery],
    ) -> List:
        """
        Merge a retro-orbital injection reported on the same date by more than
        one of LabTracks, LAS 2020, and ExaSPIM into one injection.

        The merged injection takes materials and dynamics from ExaSPIM, else
        LAS 2020, and the eye from LAS 2020. It replaces the injection in the
        LAS 2020 surgery, else the LabTracks one. The other copies are dropped.

        Parameters
        ----------
        subject_procedures : List
            All mapped subject procedures
        labtracks : List[Surgery]
            Surgeries mapped from LabTracks
        las_2020 : List[Surgery]
            Surgeries mapped from LAS 2020
        exaspim : List[Surgery]
            Surgeries mapped from ExaSPIM

        Returns
        -------
        List
            subject_procedures with merged surgeries, in the same order
        """
        ro_target = get_injection_target("RETRO_ORBITAL")

        def ro_injections(surgery) -> List:
            """RO injections in a surgery"""
            return [
                p
                for p in (getattr(surgery, "procedures", None) or [])
                if isinstance(p, Injection)
                and getattr(p, "targeted_structure", None) == ro_target
            ]

        by_date = defaultdict(lambda: defaultdict(list))
        for source, surgeries in (
            ("labtracks", labtracks),
            ("las_2020", las_2020),
            ("exaspim", exaspim),
        ):
            for surgery in surgeries:
                start_date = getattr(surgery, "start_date", None)
                if start_date and ro_injections(surgery):
                    by_date[start_date][source].append(surgery)

        # Keyed by id(surgery); None drops the surgery
        replacements = {}
        for start_date, sources in by_date.items():
            # Skip ambiguous dates: one source has more than one RO injection
            if len(sources) < 2 or any(
                len(s) > 1 or len(ro_injections(s[0])) > 1
                for s in sources.values()
            ):
                continue
            surgery = {k: v[0] for k, v in sources.items()}
            injection = {k: ro_injections(v)[0] for k, v in surgery.items()}
            detailed = injection.get("exaspim") or injection.get("las_2020")
            las_injection = injection.get("las_2020")
            fields = dict(
                injection_materials=(
                    getattr(detailed, "injection_materials", None)
                    or getattr(las_injection, "injection_materials", None)
                    or []
                ),
                dynamics=getattr(detailed, "dynamics", None) or [],
                targeted_structure=ro_target,
                relative_position=getattr(
                    las_injection, "relative_position", None
                ),
            )
            try:
                merged = Injection(**fields)
            except ValidationError:
                merged = Injection.model_construct(**fields)

            base_key = "las_2020" if "las_2020" in surgery else "labtracks"
            base = surgery[base_key]
            procedures = [
                merged if p is injection[base_key] else p
                for p in base.procedures
            ]
            for other in surgery.values():
                replacements[id(other)] = None
            replacements[id(base)] = base.model_copy(
                update={"procedures": procedures}
            )
            logging.info(
                f"Merged RO injection on {start_date} from "
                f"{', '.join(sorted(surgery))}"
            )

        merged_procedures = []
        for procedure in subject_procedures:
            procedure = replacements.get(id(procedure), procedure)
            if procedure is not None:
                merged_procedures.append(procedure)
        return merged_procedures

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
        labtracks_surgeries = []
        las_2020_surgeries = []
        exaspim_subject_procedures = []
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
        nsb_2019 = skip_duplicate_nsb_rows(
            "NSB2019", subject_id, self.nsb_2019
        )
        nsb_2023 = skip_duplicate_nsb_rows(
            "NSB2023", subject_id, self.nsb_2023
        )
        if nsb_2019:
            nsb_2019_surgeries = (
                self.map_sharepoint_response_to_aind_surgeries(
                    response=nsb_2019,
                    mapper_cls=MappedNSB2019,
                )
            )
            subject_procedures.extend(nsb_2019_surgeries)
            logging.info(
                f"Found {len(nsb_2019_surgeries)} surgeries "
                f"from NSB2019 for {subject_id}"
            )
        if nsb_2023:
            nsb_2023_surgeries = (
                self.map_sharepoint_response_to_aind_surgeries(
                    response=nsb_2023,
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

        if self.smartsheet_exaspim:
            exaspim_mapper = ExaspimProceduresMapper(
                exaspim_info=self.smartsheet_exaspim
            )
            exaspim_subject_procedures, exaspim_specimen_procedures = (
                exaspim_mapper.map_to_exaspim_procedures(subject_id)
            )
            subject_procedures.extend(exaspim_subject_procedures)
            specimen_procedures.extend(exaspim_specimen_procedures)
            logging.info(
                f"Found {len(exaspim_subject_procedures)} subject procedures "
                f"and {len(exaspim_specimen_procedures)} specimen procedures "
                f"from ExaSPIM Smartsheet for {subject_id}"
            )

        subject_procedures = self._merge_ro_injections(
            subject_procedures,
            labtracks=labtracks_surgeries,
            las_2020=las_2020_surgeries,
            exaspim=exaspim_subject_procedures,
        )

        if not subject_procedures and not specimen_procedures:
            return None
        try:
            return Procedures(
                subject_id=subject_id,
                subject_procedures=subject_procedures,
                specimen_procedures=specimen_procedures,
            )
        except ValidationError:
            return Procedures.model_construct(
                subject_id=subject_id,
                subject_procedures=subject_procedures,
                specimen_procedures=specimen_procedures,
            )

    @staticmethod
    def _get_protocol_name(procedure):
        """Gets protocol name based on procedure type"""
        if isinstance(procedure, BrainInjection):
            if getattr(procedure, "dynamics", []):
                if getattr(procedure.dynamics[0], "volume", None):
                    return ProtocolNames.INJECTION_NANOJECT.value
                elif getattr(procedure.dynamics[0], "injection_current", None):
                    return ProtocolNames.INJECTION_IONTOPHORESIS.value
        elif isinstance(procedure, Perfusion):
            return ProtocolNames.PERFUSION.value
        elif isinstance(procedure, Craniotomy):
            if procedure.protective_material == ProtectiveMaterial.DURAGEL:
                return ProtocolNames.DURAGEL_APPLICATION.value
        else:
            return None

    @staticmethod
    def _get_specimen_procedure_protocol_names(specimen_procedure):
        """Gets protocol names for specimen procedures"""

        procedure_type = getattr(specimen_procedure, "procedure_type", None)

        if procedure_type == SpecimenProcedureType.DELIPIDATION:
            return [
                ProtocolNames.DELIPIDATION_V2.value,
                ProtocolNames.SBIP_DELIPIDATION_V2.value,
            ]
        elif procedure_type == SpecimenProcedureType.IMMUNOLABELING:
            return [ProtocolNames.IMMUNOLABELING.value]
        elif procedure_type == SpecimenProcedureType.GELATION:
            return [ProtocolNames.GELATION_DIGESTION.value]
        elif procedure_type == SpecimenProcedureType.EXPANSION:
            return [ProtocolNames.EXPANSION_MOUNTING.value]
        elif procedure_type == SpecimenProcedureType.MOUNTING:
            return [ProtocolNames.EXPANSION_MOUNTING.value]
        else:
            return []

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

        for specimen_procedure in procedures.specimen_procedures:
            protocol_names = self._get_specimen_procedure_protocol_names(
                specimen_procedure
            )
            protocol_list.extend(protocol_names)

        if procedures.specimen_procedures:
            protocol_list.append(ProtocolNames.GELATIN_PREVIOUS.value)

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
                and hasattr(subject_procedure, "experimenters")
                and getattr(subject_procedure, "experimenters", [])
                # LabTracks tasks without an investigator map to [None]
                and subject_procedure.experimenters[0]
                and "NSB" in subject_procedure.experimenters[0]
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

        for specimen_procedure in procedures.specimen_procedures:
            protocol_names = self._get_specimen_procedure_protocol_names(
                specimen_procedure
            )
            protocol_ids = []
            for protocol_name in protocol_names:
                protocol_model = protocols_mapping.get(protocol_name)
                if protocol_model and getattr(protocol_model, "doi", None):
                    protocol_ids.append(protocol_model.doi)
            if protocol_ids:
                specimen_procedure.protocol_id = protocol_ids

        if procedures.specimen_procedures:
            overview_protocol = protocols_mapping.get(
                ProtocolNames.GELATIN_PREVIOUS.value
            )
            if overview_protocol and getattr(overview_protocol, "doi", None):
                overview_note = f"Overview protocol: {overview_protocol.doi}"
                if procedures.notes:
                    procedures.notes = f"{procedures.notes}; {overview_note}"
                else:
                    procedures.notes = overview_note

        return procedures

    @staticmethod
    def _tars_lookup_key(material) -> Optional[str]:
        """
        Prep lot to look up in TARS: tars_identifiers.prep_lot_number, else
        the name, which some sources (e.g. LAS 2020) set to the lot.
        """
        lot = getattr(
            getattr(material, "tars_identifiers", None),
            "prep_lot_number",
            None,
        )
        key = lot or getattr(material, "name", None)
        return key.strip() if key else None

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
                        ProceduresMapper._tars_lookup_key(material)
                        for material in procedure.injection_materials
                    ]
                    viruses.extend(v for v in virus_strains if v)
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
                        virus_strain = ProceduresMapper._tars_lookup_key(
                            injection_material
                        )
                        if (
                            isinstance(injection_material, ViralMaterial)
                            and virus_strain
                        ):
                            viral_info = tars_mapping.get(virus_strain)
                            if viral_info:
                                info_dict = viral_info.model_dump()
                                info_dict["object_type"] = "Viral material"
                                info_dict.pop("stock_titer", None)
                                # Keep the source's name if TARS has none
                                if not info_dict.get("name"):
                                    info_dict["name"] = injection_material.name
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
