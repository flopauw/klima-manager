"""Exercise Home Assistant's flow manager without starting device control."""
from unittest.mock import patch

import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry, mock_component

from custom_components.klima_manager.const import DOMAIN
from custom_components.klima_manager.migration import OLD

pytestmark = [pytest.mark.asyncio, pytest.mark.usefixtures("enable_custom_integrations")]


@pytest.fixture(autouse=True)
def mock_unrelated_components(hass):
    """Avoid bootstrapping the UI and database during config flow tests."""
    for component in ("frontend", "panel_custom", "recorder"):
        mock_component(hass, component)


async def test_user_flow_creates_single_entry(hass):
    with patch("custom_components.klima_manager.async_setup_entry", return_value=True):
        form = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
        assert form["type"] == FlowResultType.FORM
        assert form["step_id"] == "user"
        result = await hass.config_entries.flow.async_configure(form["flow_id"], {})
        await hass.async_block_till_done()
        assert result["type"] == FlowResultType.CREATE_ENTRY
        assert result["result"].unique_id == DOMAIN
        assert result["data"] == {}

        duplicate = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
        assert duplicate["type"] == FlowResultType.ABORT
        assert duplicate["reason"] == "already_configured"
        assert len(hass.config_entries.async_entries(DOMAIN)) == 1


async def test_active_predecessor_blocks_handover(hass):
    MockConfigEntry(domain=OLD).add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "disable_old"
    assert not hass.config_entries.async_entries(DOMAIN)


async def test_setup_registers_versioned_modules_in_preview(hass, hass_ws_client):
    from pathlib import Path
    from homeassistant.loader import async_get_integration

    client = await hass_ws_client(hass)
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)
    with (
        patch("homeassistant.components.panel_custom.async_register_panel") as register,
        patch("homeassistant.components.http.HomeAssistantHTTP.async_register_static_paths") as paths,
        patch.object(hass.config_entries, "async_forward_entry_setups"),
        patch.object(hass.config_entries, "async_unload_platforms", return_value=True),
        patch("homeassistant.components.frontend.async_remove_panel"),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        version = str((await async_get_integration(hass, DOMAIN)).version)
        assert entry.runtime_data.version == version
        base = f"/klima_manager_static/v{version}/"
        assert register.await_args.kwargs["module_url"] == base + "panel.js"
        files = {item.url_path: Path(item.path) for item in paths.await_args.args[0]}
        for name in ("panel.js", "schedule.js"):
            assert files[base + name].is_file()
        await client.send_json({"id": 1, "type": f"{DOMAIN}/preview"})
        preview = (await client.receive_json())["result"]
        assert preview["preview_only"]
        assert preview["control_error"] is None
        assert await hass.config_entries.async_unload(entry.entry_id)
