"""Tests session module"""

from unittest.mock import AsyncMock, MagicMock, patch

import aind_labtracks_service_async_client
import aind_tars_service_async_client
import pytest
from fastapi import FastAPI

from aind_metadata_service_server.sessions import (
    get_aind_data_schema_v1_session,
    get_labtracks_api_instance,
    get_tars_api_instance,
    lifespan,
)


class TestSession:
    """Test methods in Session Class"""

    @pytest.mark.asyncio
    async def test_get_aind_data_schema_v1_session(self):
        """Tests get_session method"""
        session = await get_aind_data_schema_v1_session().__anext__()
        base_url = str(session.base_url)
        assert "http://example.com/v1/" == base_url

    @pytest.mark.asyncio
    async def test_lifespan_shares_and_closes_api_clients(self):
        """Tests one ApiClient per backend is shared and closed on exit."""
        app = FastAPI()
        request = MagicMock(app=app)
        with patch.object(
            aind_labtracks_service_async_client.ApiClient,
            "close",
            new_callable=AsyncMock,
        ) as mock_close:
            async with lifespan(app):
                assert set(app.state.api_clients) == {
                    "labtracks",
                    "mgi",
                    "sharepoint",
                    "smartsheet",
                    "tars",
                    "dataverse",
                    "active_directory",
                    "orcid",
                }
                first = await get_labtracks_api_instance(request)
                second = await get_labtracks_api_instance(request)
                assert isinstance(
                    first, aind_labtracks_service_async_client.DefaultApi
                )
                assert first.api_client is second.api_client
                assert first.api_client is app.state.api_clients["labtracks"]
                tars = await get_tars_api_instance(request)
                assert isinstance(
                    tars, aind_tars_service_async_client.DefaultApi
                )
                mock_close.assert_not_awaited()
            mock_close.assert_awaited_once()


if __name__ == "__main__":
    pytest.main([__file__])
