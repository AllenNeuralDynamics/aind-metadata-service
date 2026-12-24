"""Module to handle procedures endpoints"""

from asyncio import gather

from fastapi import APIRouter, Depends, HTTPException, Path
from fastapi.concurrency import run_in_threadpool
from fastapi.openapi.models import Example

from aind_metadata_service_server.mappers.injection_materials import (
    InjectionMaterialsMapper,
)
from aind_metadata_service_server.mappers.procedures import ProceduresMapper
from aind_metadata_service_server.mappers.responses import map_to_response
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


@router.get(
    "/api/v2/procedures/{subject_id}",
    responses={
        400: {
            "description": "Validation error in response model.",
            "headers": {
                "X-Error-Message": {
                    "description": (
                        "A JSON-encoded list of Pydantic validation errors."
                    ),
                    "schema": {"type": "string"},
                }
            },
        },
        404: {"description": "Not found"},
    },
)
async def get_procedures(
    subject_id: str = Path(
        ...,
        openapi_examples={
            "example1": Example(
                summary="Subject ID Example 1",
                description="Example subject ID for Procedures",
                value="823508",
            ),
            "example2": Example(
                summary="Subject ID Example 2",
                description="Example subject ID for Procedures",
                value="632269",
            ),
            "example3": Example(
                summary="Subject ID Example 3",
                description="Example subject ID for Procedures",
                value="656374",
            ),
            "example4": Example(
                summary="Subject ID Example 4",
                description="Example subject ID for Procedures",
                value="762287",
            ),
            "example5": Example(
                summary="Subject ID Example 5",
                description="Example subject ID for Procedures",
                value="822178",
            ),
        },
    ),
    labtracks_api_instance=Depends(get_labtracks_api_instance),
    sharepoint_api_instance=Depends(get_sharepoint_api_instance),
    smartsheet_api_instance=Depends(get_smartsheet_api_instance),
    dataverse_api_instance=Depends(get_dataverse_api_instance),
    tars_api_instance=Depends(get_tars_api_instance),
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
        sharepoint_api_instance.get_las2020(subject_id, _request_timeout=30)
    )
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
        dataverse_api_instance.get_water_restriction(
            mouse_id=subject_id, _request_timeout=30
        )
    )
    tasks.append(
        dataverse_api_instance.get_histology(
            subject_id=subject_id, _request_timeout=30
        )
    )
    tasks.append(
        smartsheet_api_instance.get_perfusions(subject_id, _request_timeout=20)
    )
    tasks.append(
        smartsheet_api_instance.get_exaspim_info(
            subject_id, _request_timeout=100
        )
    )
    (
        labtracks_response,
        las_2020_response,
        nsb_2019_response,
        nsb_2023_response,
        nsb_present_response,
        dataverse_wr_response,
        dataverse_histology_response,
        smartsheet_perfusion_response,
        smartsheet_exaspim_response,
    ) = await gather(*tasks)

    mapper = ProceduresMapper(
        labtracks_tasks=labtracks_response,
        las_2020=las_2020_response,
        nsb_2019=nsb_2019_response,
        nsb_2023=nsb_2023_response,
        nsb_present=nsb_present_response,
        smartsheet_perfusion=smartsheet_perfusion_response,
        dataverse_water_restriction=dataverse_wr_response,
        dataverse_histology=dataverse_histology_response,
        smartsheet_exaspim=smartsheet_exaspim_response,
    )
    # Mapping is blocking, so keep it off the event loop
    procedures = await run_in_threadpool(
        mapper.map_responses_to_aind_procedures, subject_id
    )
    if not procedures:
        raise HTTPException(status_code=404, detail="Not found")

    async def get_protocols_mapping() -> dict:
        """Fetch protocols from smartsheet for the mapped procedures."""
        protocol_names = mapper.get_protocols_list(procedures)
        protocol_tasks = [
            smartsheet_api_instance.get_protocols(protocol_name=protocol_name)
            for protocol_name in protocol_names
        ]
        protocol_results = (
            await gather(*protocol_tasks) if protocol_tasks else []
        )
        return {
            name: (records[0] if records else None)
            for name, records in zip(protocol_names, protocol_results)
        }

    async def get_tars_mapping() -> dict:
        """Fetch injection materials from tars for the mapped procedures."""
        # Injections can share a lot, so look up each lot only once
        viruses = list(dict.fromkeys(mapper.get_virus_strains(procedures)))
        viral_prep_tasks = [
            tars_api_instance.get_viral_prep_lots(
                lot=virus_strain, _request_timeout=10
            )
            for virus_strain in viruses
        ]
        viral_prep_results = (
            await gather(*viral_prep_tasks) if viral_prep_tasks else []
        )
        virus_mappers_by_strain = {}
        virus_ids_to_fetch = []
        virus_id_to_strain_mapper = []

        for virus_strain, tars_prep_lot_response in zip(
            viruses, viral_prep_results
        ):
            tars_mappers = [
                InjectionMaterialsMapper(tars_prep_lot_data=prep_lot_data)
                for prep_lot_data in tars_prep_lot_response
            ]
            virus_mappers_by_strain[virus_strain] = tars_mappers

            for tars_mapper in tars_mappers:
                if tars_mapper.virus_id:
                    virus_ids_to_fetch.append(tars_mapper.virus_id)
                    virus_id_to_strain_mapper.append(
                        (virus_strain, tars_mapper)
                    )

        if virus_ids_to_fetch:
            # Prep lots can share a virus, so look up each virus only once
            unique_virus_ids = list(dict.fromkeys(virus_ids_to_fetch))
            virus_tasks = [
                tars_api_instance.get_viruses(
                    name=virus_id, _request_timeout=10
                )
                for virus_id in unique_virus_ids
            ]
            virus_data_by_id = dict(
                zip(unique_virus_ids, await gather(*virus_tasks))
            )
            for _, tars_mapper in virus_id_to_strain_mapper:
                tars_mapper.virus_data = virus_data_by_id[tars_mapper.virus_id]

        tars_mapping = {}
        for virus_strain, mappers in virus_mappers_by_strain.items():
            if mappers:
                tars_mapping[virus_strain] = mappers[
                    0
                ].map_to_viral_material_information()
            else:
                tars_mapping[virus_strain] = None
        return tars_mapping

    # protocols (smartsheet) and injection materials (tars) are independent,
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
    return map_to_response(procedures)


@router.get(
    "/api/v2/smartsheet/exaspim_procedures/{subject_id}",
    responses={
        400: {
            "description": "Validation error in response model.",
            "headers": {
                "X-Error-Message": {
                    "description": (
                        "A JSON-encoded list of Pydantic validation errors."
                    ),
                    "schema": {"type": "string"},
                }
            },
        },
        404: {"description": "Not found"},
    },
)
async def get_exaspim_procedures(
    subject_id: str = Path(
        ...,
        openapi_examples={
            "example1": Example(
                summary="Subject ID Example 1",
                description="Example specimen ID for ExaSPIM Procedures",
                value="822178",
            ),
        },
    ),
    smartsheet_api_instance=Depends(get_smartsheet_api_instance),
):
    """
    ## ExaSPIM Procedures
    Return ExaSPIM procedure metadata from Smartsheet
    """
    smartsheet_exaspim_response = (
        await smartsheet_api_instance.get_exaspim_info(
            subject_id, _request_timeout=120
        )
    )
    if not smartsheet_exaspim_response:
        raise HTTPException(status_code=404, detail="Not found")

    return smartsheet_exaspim_response
