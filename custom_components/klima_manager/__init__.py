"""Klima Manager: local heating integration."""
from .const import DOMAIN, STORAGE_VERSION

async def async_setup_entry(hass, entry):
    from pathlib import Path
    from homeassistant.components import panel_custom
    from homeassistant.components.http import StaticPathConfig
    from homeassistant.helpers.storage import Store
    from .manager import HeatingManager
    from .runtime import Runtime
    from .air_runtime import AirRuntime
    from .analysis_journal import AnalysisJournal
    from .room_entities import publish
    from .websocket import register_api, sample_preview
    from datetime import timedelta
    from homeassistant.helpers.event import async_track_time_interval
    from homeassistant.core import callback
    from homeassistant.const import EVENT_STATE_CHANGED, EVENT_HOMEASSISTANT_STARTED
    store = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}")
    config = await store.async_load()
    if config is None and entry.data.get("migration"):
        from .migration import import_once
        config = await import_once(hass, entry, store)
    if config is None:
        config = {"rooms": [], "rules": []}
    from homeassistant.loader import async_get_integration

    def state_for(entity_id):
        state = hass.states.get(entity_id)
        return state.state if state is not None else None

    integration = await async_get_integration(hass, DOMAIN)
    entry.runtime_data = HeatingManager(store, config, state_for=state_for)
    entry.runtime_data.version = str(integration.version)
    entry.runtime_data.journal=AnalysisJournal(Store(hass,1,f'{DOMAIN}.analysis.{entry.entry_id}'))
    await entry.runtime_data.journal.load()
    entry.runtime_data.journal.record('integration_setup',entry.runtime_data.configuration())
    runtime = Runtime(hass, entry, entry.runtime_data,
                      lambda h, m: sample_preview(h, m, include_air=False))
    air = AirRuntime(hass, entry, entry.runtime_data)
    entry.runtime_data.air = air
    await air.setup(entry)
    entry.runtime_data.control = runtime
    await runtime.setup()
    register_api(hass)
    url = f"/klima_manager_static/v{entry.runtime_data.version}/panel.js"
    if not hass.data.get(f"{DOMAIN}_static_registered"):
        await hass.http.async_register_static_paths([
            StaticPathConfig(url.rsplit("/", 1)[0] + "/schedule.js", str(Path(__file__).parent / "frontend" / "schedule.js"), False),
            StaticPathConfig(url, str(Path(__file__).parent / "frontend" / "panel.js"), False),
            StaticPathConfig("/klima_manager_static/cards.js", str(Path(__file__).parent / "frontend" / "cards.js"), False)
        ])
        hass.data[f"{DOMAIN}_static_registered"] = True
    await panel_custom.async_register_panel(
        hass, frontend_url_path="klima-manager",
        webcomponent_name="klima-manager-panel", module_url=url,
        sidebar_title="Klima Manager", sidebar_icon="mdi:radiator",
        require_admin=True, embed_iframe=False,
    )
    @callback
    def sample(_now):
        sample_preview(hass, entry.runtime_data)
    entry.async_on_unload(async_track_time_interval(hass, sample, timedelta(minutes=5)))
    entry.async_on_unload(async_track_time_interval(hass, runtime.tick, timedelta(seconds=30)))
    @callback
    def changed(event):
        entity=event.data.get("entity_id")
        air.changed(entity)
        # Climate state feedback is handled by the periodic safety pass,
        # avoiding command feedback loops.
        if entity in runtime.legacy or (entity and not entity.startswith("climate.") and entity in runtime.manager.control_entities()):
            runtime.request_tick()
    entry.async_on_unload(hass.bus.async_listen(EVENT_STATE_CHANGED, changed))
    entry.runtime_data.publish_entities=lambda:publish(hass,entry)
    await hass.config_entries.async_forward_entry_setups(entry,["climate","sensor","binary_sensor"])
    publish(hass,entry)
    @callback
    def refresh_entities(_now):
        publish(hass,entry)
    entry.async_on_unload(async_track_time_interval(hass,refresh_entities,timedelta(seconds=5)))
    sample(None)
    if hass.is_running:
        hass.async_create_task(runtime.startup())
    else:
        async def started(_event):
            await runtime.startup()
        entry.async_on_unload(hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, started))
    return True

async def async_unload_entry(hass, entry):
    from homeassistant.components import frontend
    if not await hass.config_entries.async_unload_platforms(entry,["climate","sensor","binary_sensor"]):
        return False
    entry.runtime_data.air.closed = True
    await entry.runtime_data.control.close()
    await entry.runtime_data.journal.flush()
    frontend.async_remove_panel(hass, "klima-manager")
    entry.runtime_data = None
    return True
