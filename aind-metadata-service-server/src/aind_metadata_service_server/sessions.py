"""Module to handle sessions to different backends."""

from contextlib import AsyncExitStack, asynccontextmanager
from typing import AsyncGenerator, AsyncIterator

import aind_active_directory_service_async_client
import aind_dataverse_service_async_client
import aind_labtracks_service_async_client
import aind_mgi_service_async_client
import aind_sharepoint_service_async_client
import aind_smartsheet_service_async_client
import aind_tars_service_async_client
import orcid_service_async_client
from aind_data_access_api.document_db import Client as DocDBClient
from fastapi import FastAPI, Request
from httpx import AsyncClient

from aind_metadata_service_server.configs import get_settings

settings = get_settings()
labtracks_config = aind_labtracks_service_async_client.Configuration(
    host=settings.labtracks_host.unicode_string().strip("/")
)
mgi_config = aind_mgi_service_async_client.Configuration(
    host=settings.mgi_host.unicode_string().strip("/")
)
sharepoint_config = aind_sharepoint_service_async_client.Configuration(
    host=settings.sharepoint_host.unicode_string().strip("/")
)
smartsheet_config = aind_smartsheet_service_async_client.Configuration(
    host=settings.smartsheet_host.unicode_string().strip("/")
)
tars_config = aind_tars_service_async_client.Configuration(
    host=settings.tars_host.unicode_string().strip("/")
)
dataverse_config = aind_dataverse_service_async_client.Configuration(
    host=settings.dataverse_host.unicode_string().strip("/")
)
active_directory_config = (
    aind_active_directory_service_async_client.Configuration(
        host=settings.active_directory_host.unicode_string().strip("/")
    )
)
orcid_config = orcid_service_async_client.Configuration(
    host=settings.orcid_host.unicode_string().strip("/")
)

_api_clients = {
    "labtracks": (aind_labtracks_service_async_client, labtracks_config),
    "mgi": (aind_mgi_service_async_client, mgi_config),
    "sharepoint": (aind_sharepoint_service_async_client, sharepoint_config),
    "smartsheet": (aind_smartsheet_service_async_client, smartsheet_config),
    "tars": (aind_tars_service_async_client, tars_config),
    "dataverse": (aind_dataverse_service_async_client, dataverse_config),
    "active_directory": (
        aind_active_directory_service_async_client,
        active_directory_config,
    ),
    "orcid": (orcid_service_async_client, orcid_config),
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


async def get_sharepoint_api_instance(
    request: Request,
) -> aind_sharepoint_service_async_client.DefaultApi:
    """
    Return a DefaultApi object that uses the shared ApiClient.
    """
    return aind_sharepoint_service_async_client.DefaultApi(
        request.app.state.api_clients["sharepoint"]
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


async def get_tars_api_instance(
    request: Request,
) -> aind_tars_service_async_client.DefaultApi:
    """
    Return a DefaultApi object that uses the shared ApiClient.
    """
    return aind_tars_service_async_client.DefaultApi(
        request.app.state.api_clients["tars"]
    )


async def get_aind_data_schema_v1_session() -> (
    AsyncGenerator[AsyncClient, None]
):
    """
    Yield an async session object. This will automatically close the session
    when finished.
    """
    async with AsyncClient(
        base_url=settings.aind_data_schema_v1_host.unicode_string()
    ) as session:
        yield session


async def get_dataverse_api_instance(
    request: Request,
) -> aind_dataverse_service_async_client.DefaultApi:
    """
    Return a DefaultApi object that uses the shared ApiClient.
    """
    return aind_dataverse_service_async_client.DefaultApi(
        request.app.state.api_clients["dataverse"]
    )


async def get_active_directory_api_instance(
    request: Request,
) -> aind_active_directory_service_async_client.DefaultApi:
    """
    Return a DefaultApi object that uses the shared ApiClient.
    """
    return aind_active_directory_service_async_client.DefaultApi(
        request.app.state.api_clients["active_directory"]
    )


async def get_orcid_api_instance(
    request: Request,
) -> orcid_service_async_client.DefaultApi:
    """
    Return a DefaultApi object that uses the shared ApiClient.
    """
    return orcid_service_async_client.DefaultApi(
        request.app.state.api_clients["orcid"]
    )


def get_instruments_client() -> DocDBClient:
    """
    Returns a client to read/write instruments.
    """
    return DocDBClient(
        host=settings.docdb_api_host,
        database="metadata_files",
        collection="instruments",
    )
