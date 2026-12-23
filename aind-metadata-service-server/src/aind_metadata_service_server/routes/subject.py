"""Module to handle subject endpoints"""

import logging

from fastapi import APIRouter, Depends, HTTPException, Path, Query

from aind_metadata_service_server.mappers.responses import (
    map_to_conflict_response,
    map_to_response,
)
from aind_metadata_service_server.mappers.subject import SubjectMapper
from aind_metadata_service_server.sessions import (
    get_labtracks_api_instance,
    get_mgi_api_instance,
)

router = APIRouter()


@router.get(
    "/api/v2/subject/{subject_id}",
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
        406: {"description": "Invalid subject ID"},
        409: {
            "description": "More than one subject found; all are returned.",
            "headers": {
                "X-Error-Message": {
                    "description": "Why the records conflict.",
                    "schema": {"type": "string"},
                }
            },
        },
    },
)
async def get_subject(
    subject_id: str = Path(
        ...,
        openapi_examples={
            "default": {
                "summary": "A sample subject ID",
                "description": "Example subject ID for LabTracks",
                "value": "632269",
            }
        },
    ),
    labtracks_api_instance=Depends(get_labtracks_api_instance),
    mgi_api_instance=Depends(get_mgi_api_instance),
):
    """
    ## Subject
    Return Subject metadata.
    """
    if not subject_id.isdigit():
        raise HTTPException(
            status_code=406,
            detail=(
                f"Subject ID {subject_id} is not valid."
                " Please specify a numeric subject ID."
            ),
        )

    labtracks_response = await labtracks_api_instance.get_subject(
        subject_id, _request_timeout=10
    )
    mappers = [
        SubjectMapper(labtracks_subject=labtracks_subject)
        for labtracks_subject in labtracks_response
    ]

    for mapper in mappers:
        mgi_info = []
        allele_names = mapper.get_allele_names_from_genotype()
        for allele_name in allele_names:
            logging.warning(
                f"Skipping allele {allele_name} search for {subject_id}"
            )
            # api_response = await mgi_api_instance.get_allele_info(
            #     allele_name=allele_name, _request_timeout=30
            # )
            # mgi_info.extend(api_response)
        mapper.mgi_info = mgi_info

    subjects = [mapper.map_to_aind_subject() for mapper in mappers]
    if len(subjects) == 0:
        raise HTTPException(status_code=404, detail="Not found")
    elif len(subjects) > 1:
        logging.error(f"Too many responses for {subject_id}!")
        return map_to_conflict_response(
            subjects, "Multiple LabTracks records found for subject_id"
        )
    else:
        return map_to_response(subjects[0])


@router.get(
    "/api/v2/labtracks/subject",
    responses={
        404: {"description": "Not found"},
        406: {"description": "Invalid subject ID"},
    },
)
async def get_labtracks_subject(
    subject_id: str = Query(
        ...,
        openapi_examples={
            "default": {
                "summary": "A sample subject ID",
                "description": "Example subject ID for LabTracks",
                "value": "632269",
            }
        },
    ),
    labtracks_api_instance=Depends(get_labtracks_api_instance),
):
    """
    ## LabTracks Subject
    Return LabTracks Subject metadata.
    """
    if not subject_id.isdigit():
        raise HTTPException(
            status_code=406,
            detail=(
                f"Subject ID {subject_id} is not valid."
                " Please specify a numeric subject ID."
            ),
        )

    labtracks_response = await labtracks_api_instance.get_subject(
        subject_id, _request_timeout=10
    )
    if not labtracks_response:
        raise HTTPException(status_code=404, detail="Not found")
    return labtracks_response


@router.get(
    "/api/v2/labtracks/subject_by_protocol_number",
    responses={
        404: {"description": "Not found"},
    },
)
async def get_labtracks_subject_by_protocol_number(
    protocol_number: str = Query(
        ...,
        openapi_examples={
            "default": {
                "summary": "A protocol number",
                "description": "Example protocol number to use.",
                "value": "0401",
            }
        },
    ),
    labtracks_api_instance=Depends(get_labtracks_api_instance),
):
    """
    ## LabTracks Subject
    Return LabTracks Subject metadata for a given protocol number.
    """

    labtracks_response = (
        await labtracks_api_instance.get_subject_by_protocol_number(
            protocol_number=protocol_number, _request_timeout=30
        )
    )
    return labtracks_response
