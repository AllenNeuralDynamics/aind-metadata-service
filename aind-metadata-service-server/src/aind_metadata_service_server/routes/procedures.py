"""Module to handle subject endpoints"""

from asyncio import gather

from fastapi import APIRouter, Depends, Path
from fastapi.openapi.models import Example

from aind_metadata_service_server.mappers.injection_materials import TarsMapper
from aind_metadata_service_server.mappers.procedures import ProceduresMapper
from aind_metadata_service_server.response_handler import (
    ModelResponse,
    StatusCodes,
)
from aind_metadata_service_server.sessions import (
    get_dataverse_api_instance,
    get_labtracks_api_instance,
    get_sharepoint_api_instance,
    get_smartsheet_api_instance,
    get_tars_api_instance,
)

router = APIRouter()


async def _empty_list() -> list:
    """Awaitable placeholder that returns an empty list."""
    return []


@router.get("/procedures/{subject_id}")
async def get_procedures(
    subject_id: str = Path(
        ...,
        openapi_examples={
            "example1": Example(
                summary="Subject ID Example 1",
                description="Example subject ID for Procedures",
                value="632269",
            ),
            "example2": Example(
                summary="Subject ID Example 2",
                description="Example subject ID for Procedures",
                value="656374",
            ),
            "example3": Example(
                summary="Subject ID Example 3",
                description="Example subject ID for Procedures",
                value="804998",
            ),
        },
    ),
    labtracks_api_instance=Depends(get_labtracks_api_instance),
    sharepoint_api_instance=Depends(get_sharepoint_api_instance),
    smartsheet_api_instance=Depends(get_smartsheet_api_instance),
    tars_api_instance=Depends(get_tars_api_instance),
    dataverse_api_instance=Depends(get_dataverse_api_instance),
):
    """
    ## Procedures
    Return Procedure metadata.
    """

    tasks = list()
    if subject_id.isdigit():
        tasks.append(
            labtracks_api_instance.get_tasks(subject_id, _request_timeout=20)
        )
    else:
        # LabTracks only has integer subject ids; skip the call otherwise
        tasks.append(_empty_list())
    tasks.append(
        sharepoint_api_instance.get_nsb2019(subject_id, _request_timeout=20)
    )
    tasks.append(
        sharepoint_api_instance.get_nsb2023(subject_id, _request_timeout=20)
    )
    tasks.append(
        sharepoint_api_instance.get_nsb_present(
            subject_id, _request_timeout=20
        )
    )
    tasks.append(
        sharepoint_api_instance.get_las2020(subject_id, _request_timeout=30)
    )
    tasks.append(
        smartsheet_api_instance.get_perfusions(subject_id, _request_timeout=20)
    )
    tasks.append(
        dataverse_api_instance.get_water_restriction(
            mouse_id=subject_id, _request_timeout=30
        )
    )
    tasks.append(
        dataverse_api_instance.get_histology(
            subject_id=subject_id, _request_timeout=30
        )
    )
    (
        labtracks_response,
        nsb_2019_response,
        nsb_2023_response,
        nsb_present_response,
        las_2020_response,
        smartsheet_perfusion_response,
        dataverse_wr_response,
        dataverse_histology_response,
    ) = await gather(*tasks)
    mapper = ProceduresMapper(
        labtracks_tasks=labtracks_response,
        nsb_2019=nsb_2019_response,
        nsb_2023=nsb_2023_response,
        nsb_present=nsb_present_response,
        las_2020=las_2020_response,
        smartsheet_perfusion=smartsheet_perfusion_response,
        dataverse_water_restriction=dataverse_wr_response,
        dataverse_histology=dataverse_histology_response,
    )
    procedures = mapper.map_responses_to_aind_procedures(subject_id)
    if procedures is None:
        no_data_response = ModelResponse.no_data_found_error_response()
        return no_data_response.map_to_json_response()

    async def get_protocols_mapping() -> dict:
        """Fetch protocols from smartsheet for the mapped procedures."""
        protocol_names = mapper.get_protocols_list(procedures)
        protocol_results = await gather(
            *[
                smartsheet_api_instance.get_protocols(
                    protocol_name=protocol_name
                )
                for protocol_name in protocol_names
            ]
        )
        return {
            name: (records[0] if records else None)
            for name, records in zip(protocol_names, protocol_results)
        }

    async def get_tars_mapping() -> dict:
        """Fetch injection materials from TARS for the mapped procedures."""
        # Injections can share a lot, so look up each lot only once
        viruses = list(dict.fromkeys(mapper.get_virus_strains(procedures)))
        prep_lot_responses = await gather(
            *[
                tars_api_instance.get_viral_prep_lots(
                    lot=virus_strain, _request_timeout=10
                )
                for virus_strain in viruses
            ]
        )
        tars_mappers_by_strain = [
            (
                virus_strain,
                [
                    TarsMapper(prep_lot_data=prep_lot_data)
                    for prep_lot_data in prep_lot_response
                ],
            )
            for virus_strain, prep_lot_response in zip(
                viruses, prep_lot_responses
            )
        ]
        mappers_with_virus = [
            tars_mapper
            for _, tars_mappers in tars_mappers_by_strain
            for tars_mapper in tars_mappers
            if tars_mapper.virus_id
        ]
        # Prep lots can share a virus, so look up each virus only once
        virus_ids = list(dict.fromkeys(m.virus_id for m in mappers_with_virus))
        virus_responses = await gather(
            *[
                tars_api_instance.get_viruses(
                    name=virus_id, _request_timeout=10
                )
                for virus_id in virus_ids
            ]
        )
        virus_data_by_id = dict(zip(virus_ids, virus_responses))
        for tars_mapper in mappers_with_virus:
            tars_mapper.virus_data = virus_data_by_id[tars_mapper.virus_id]
        tars_mapping = {}
        for virus_strain, tars_mappers in tars_mappers_by_strain:
            for tars_mapper in tars_mappers:
                tars_mapping[virus_strain] = (
                    tars_mapper.map_to_viral_material_information()
                )
        return tars_mapping

    # protocols (smartsheet) and injection materials (TARS) are independent,
    # so fetch them concurrently, then integrate them in order
    protocols_mapping, tars_mapping = await gather(
        get_protocols_mapping(), get_tars_mapping()
    )
    procedures = mapper.integrate_protocols_into_aind_procedures(
        procedures, protocols_mapping
    )
    procedures = mapper.integrate_injection_materials_into_aind_procedures(
        procedures, tars_mapping
    )
    response_handler = ModelResponse(
        aind_models=[procedures], status_code=StatusCodes.DB_RESPONDED
    )
    response = response_handler.map_to_json_response()
    return response
