"""Validates aind models and maps to a JSONResponse."""

import logging
from typing import List, Union

from fastapi.responses import JSONResponse
from pydantic import BaseModel, ValidationError


def map_to_response(model: Union[BaseModel, List[BaseModel]]) -> JSONResponse:
    """
    Maps a pydantic model to a JSONResponse message. If the model is valid,
    then it will return a 200 status code. If the model is not valid, then it
    will return a 400 status code with the validation errors in the headers
    under the 'X-Error-Message' key.
    """

    try:
        if isinstance(model, list):
            for item in model:
                item.model_validate(item.model_dump())
            content = [item.model_dump(mode="json") for item in model]
        else:
            validate = model.model_validate(model.model_dump())
            content = validate.model_dump(mode="json")
        return JSONResponse(content=content)
    except ValidationError as e:
        if isinstance(model, list):
            content = [item.model_dump(mode="json") for item in model]
        else:
            content = model.model_dump(mode="json")

        errors = e.json(
            include_url=False, include_context=False, include_input=False
        )
        errors_encoded = errors.encode("utf-8")
        if len(errors_encoded) >= (3800):
            errors = "Too many validation errors. Please validate locally."

        logging.warning(errors)
        return JSONResponse(
            status_code=400,
            content=content,
            headers={"X-Error-Message": errors},
        )


def map_to_conflict_response(
    models: List[BaseModel], message: str
) -> JSONResponse:
    """
    Maps several models that match a single requested record to a 409
    response. All the models are returned so the conflicting records can be
    reviewed, and the message is in the headers under the 'X-Error-Message'
    key.
    """
    return JSONResponse(
        status_code=409,
        content=[model.model_dump(mode="json") for model in models],
        headers={"X-Error-Message": message},
    )
