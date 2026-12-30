"""Recorded UI gesture wire compatibility."""
import json

from mockarty import UITest


def test_mobile_gestures() -> None:
    test = (
        UITest("swipe").platform("android").app_id("org.example.app")
        .swipe(0, 1600, 480, 0, 325).scroll("down").swipe_direction("right").press("", "Back")
    )
    payload = json.loads(test.to_json())
    assert payload["appId"] == "org.example.app"
    assert payload["platform"] == "android"
    assert payload["actions"] == [
        {"type": "swipe", "extras": {"x1": 0, "y1": 1600, "x2": 480, "y2": 0, "durationMs": 325}},
        {"type": "scroll", "extras": {"direction": "down"}},
        {"type": "swipe", "extras": {"direction": "right"}},
        {"type": "press", "key": "Back", "value": "Back"},
    ]


def test_absolute_web_scroll() -> None:
    body = UITest("web").navigate("https://example.test").scroll_to(0, 125.75).to_dict()
    assert "appId" not in body
    assert body["platform"] == "web"
    assert body["actions"][0]["url"] == body["startUrl"] == "https://example.test"
    assert body["actions"][1] == {"type": "scroll", "extras": {"x": 0, "y": 125.75}}
