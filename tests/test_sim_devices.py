# Copyright (c) 2026 HeRo Developers
# Author: Leonhard Hesse
# Created: December 2026

"""Simulated devices and their shared state."""

import pytest

import hal.sim.state as simState
from hal.sim.devices import SimEncoder, SimLedStrip, SimLightSensor, SimNetwork


@pytest.fixture(autouse=True)
def freshState(monkeypatch):
    """Each test gets its own simulator state."""
    import hal.sim.devices as devices
    state = simState.SimState()
    monkeypatch.setattr(simState, "state", state)
    monkeypatch.setattr(devices, "state", state)
    monkeypatch.setattr(simState.time, "sleep", lambda s: None)
    return state


def test_led_strip_publishes_on_show(freshState):
    strip = SimLedStrip("front", 3)
    strip.setBrightness(42)
    strip.setPixelColor(1, 0x00FF0000)
    assert "front" not in freshState.snapshot()["strips"]
    strip.show()
    published = freshState.snapshot()["strips"]["front"]
    assert published == {"pixels": [0, 0x00FF0000, 0], "brightness": 42}


def test_light_sensor_follows_state(freshState):
    sensor = SimLightSensor()
    freshState.setVisible(1234)
    assert sensor.visible == 1234
    freshState.setVisible(-5)
    assert sensor.visible == 0


def test_encoder_actions(freshState):
    events = []
    encoder = SimEncoder(lambda cw: events.append(("rotate", cw)),
                         lambda pressed: events.append(("button", pressed)))
    for action in ("cw", "ccw", "press", "release"):
        freshState.encoderAction(action)
    assert events == [("rotate", True), ("rotate", False), ("button", True), ("button", False)]
    with pytest.raises(ValueError):
        freshState.encoderAction("spin")
    encoder.close()
    with pytest.raises(RuntimeError):
        freshState.encoderAction("cw")


def test_network_connect(freshState):
    network = SimNetwork()
    networks = []
    assert network.getAvailableWifiNetworks(networks) is False
    assert networks[0::2] == list(simState.FAKE_NETWORKS)
    assert network.connectNewWifi("Gast", "short") == 99
    assert network.connectNewWifi("Unknown", "long enough") != 0
    assert network.connectNewWifi("Gast", "long enough") == 0
    assert "Gast" in freshState.snapshot()["knownNetworks"]


def test_network_falls_back_to_access_point(freshState):
    network = SimNetwork()
    network.restartHotspotService()
    assert not network.hotspotIsActive()        # MyWifi is known and in range
    network.setToDefault()
    network.restartHotspotService()
    assert network.hotspotIsActive()
