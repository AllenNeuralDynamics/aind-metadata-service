"""Module for settings to connect to backend"""

from typing import Optional

from pydantic import Field, HttpUrl, RedisDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    ### Settings needed to connect to a database or website.
    We will just connect to an example website.
    """

    model_config = SettingsConfigDict(env_prefix="AIND_METADATA_SERVICE_")

    labtracks_host: HttpUrl = Field(
        ..., description="Host address for labtracks endpoint"
    )
    mgi_host: HttpUrl = Field(..., description="Host address for mgi endpoint")
    sharepoint_host: HttpUrl = Field(
        ..., description="Host address for sharepoint endpoint"
    )
    tars_host: HttpUrl = Field(
        ..., description="Host address for tars endpoint"
    )
    smartsheet_host: HttpUrl = Field(
        ..., description="Host address for smartsheet endpoint"
    )
    aind_data_schema_v1_host: HttpUrl = Field(
        ..., description="Host address for v1 service"
    )
    docdb_api_host: str = Field(
        ..., description="Host address for data access api"
    )
    dataverse_host: HttpUrl = Field(
        ..., description="Host address for dataverse endpoint"
    )
    active_directory_host: HttpUrl = Field(
        ..., description="Host address for active directory endpoint"
    )
    orcid_host: HttpUrl = Field(
        ..., description="Host address for orcid endpoint"
    )
    redis_url: Optional[RedisDsn] = Field(
        default=None,
        description=(
            "Redis url for caching EMAPA lookups. Cached in-process if unset."
        ),
    )


def get_settings():
    """Return Settings object"""
    return Settings()
