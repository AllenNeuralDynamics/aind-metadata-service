"""Module to handle sessions to different backends."""

from contextlib import AsyncExitStack, asynccontextmanager
from typing import AsyncIterator

import aind_dataverse_service_async_client
import aind_labtracks_service_async_client
import aind_mgi_service_async_client
import aind_sharepoint_service_async_client
import aind_smartsheet_service_async_client
import aind_tars_service_async_client
from fastapi import FastAPI, Request

from aind_metadata_service_server.configs import get_settings

settings = get_settings()
labtracks_config = aind_labtracks_service_async_client.Configuration(
    host=settings.labtracks_host.unicode_string().strip("/")
)
mgi_config = aind_mgi_service_async_client.Configuration(
    host=settings.mgi_host.unicode_string().strip("/")
)
smartsheet_config = aind_smartsheet_service_async_client.Configuration(
    host=settings.smartsheet_host.unicode_string().strip("/")
)
sharepoint_config = aind_sharepoint_service_async_client.Configuration(
    host=settings.sharepoint_host.unicode_string().strip("/")
)
tars_config = aind_tars_service_async_client.Configuration(
    host=settings.tars_host.unicode_string().strip("/")
)
dataverse_config = aind_dataverse_service_async_client.Configuration(
    host=settings.dataverse_host.unicode_string().strip("/")
)

_api_clients = {
    "labtracks": (aind_labtracks_service_async_client, labtracks_config),
    "mgi": (aind_mgi_service_async_client, mgi_config),
    "smartsheet": (aind_smartsheet_service_async_client, smartsheet_config),
    "sharepoint": (aind_sharepoint_service_async_client, sharepoint_config),
    "tars": (aind_tars_service_async_client, tars_config),
    "dataverse": (aind_dataverse_service_async_client, dataverse_config),
}


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """
    Open one ApiClient per backend for the lifetime of the app, so requests
    reuse connections instead of opening new sessions every time.
    """
    async with AsyncExitStack() as stack:
        app.state.api_clients = {
            name: await stack.enter_async_context(module.ApiClient(config))
            for name, (module, config) in _api_clients.items()
        }
        yield


async def get_labtracks_api_instance(
    request: Request,
) -> aind_labtracks_service_async_client.DefaultApi:
    """
    Return a DefaultApi object that uses the shared ApiClient.
    """
    return aind_labtracks_service_async_client.DefaultApi(
        request.app.state.api_clients["labtracks"]
    )


async def get_mgi_api_instance(
    request: Request,
) -> aind_mgi_service_async_client.DefaultApi:
    """
    Return a DefaultApi object that uses the shared ApiClient.
    """
    return aind_mgi_service_async_client.DefaultApi(
        request.app.state.api_clients["mgi"]
    )


async def get_smartsheet_api_instance(
    request: Request,
) -> aind_smartsheet_service_async_client.DefaultApi:
    """
    Return a DefaultApi object that uses the shared ApiClient.
    """
    return aind_smartsheet_service_async_client.DefaultApi(
        request.app.state.api_clients["smartsheet"]
    )


async def get_sharepoint_api_instance(
    request: Request,
) -> aind_sharepoint_service_async_client.DefaultApi:
    """
    Return a DefaultApi object that uses the shared ApiClient.
    """
    return aind_sharepoint_service_async_client.DefaultApi(
        request.app.state.api_clients["sharepoint"]
    )


async def get_tars_api_instance(
    request: Request,
) -> aind_tars_service_async_client.DefaultApi:
    """
    Return a DefaultApi object that uses the shared ApiClient.
    """
    return aind_tars_service_async_client.DefaultApi(
        request.app.state.api_clients["tars"]
    )


async def get_dataverse_api_instance(
    request: Request,
) -> aind_dataverse_service_async_client.DefaultApi:
    """
    Return a DefaultApi object that uses the shared ApiClient.
    """
    return aind_dataverse_service_async_client.DefaultApi(
        request.app.state.api_clients["dataverse"]
    )
