"""API-тесты парсинга загруженных файлов маршрутов."""

import pytest

GPX_SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1">
  <trk><trkseg>
    <trkpt lat="54.190061" lon="45.170224"><ele>150</ele></trkpt>
    <trkpt lat="54.149532" lon="45.124563"><ele>120</ele></trkpt>
  </trkseg></trk>
</gpx>
"""

TCX_SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<TrainingCenterDatabase xmlns="http://www.garmin.com/xmlschemas/TrainingCenterDatabase/v2">
  <Activity><Lap><Track>
    <Trackpoint>
      <Position><LatitudeDegrees>55.7558</LatitudeDegrees><LongitudeDegrees>37.6173</LongitudeDegrees></Position>
    </Trackpoint>
    <Trackpoint>
      <Position><LatitudeDegrees>59.9386</LatitudeDegrees><LongitudeDegrees>30.3141</LongitudeDegrees></Position>
    </Trackpoint>
  </Track></Lap></Activity>
</TrainingCenterDatabase>
"""

KML_SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2"><Document><Placemark><LineString>
  <coordinates>37.6173,55.7558 30.3141,59.9386</coordinates>
</LineString></Placemark></Document></kml>
"""


def test_parse_gpx_upload(client, register_user):
    _, headers = register_user()
    resp = client.post(
        "/routes/parse",
        headers=headers,
        files={"file": ("walk.gpx", GPX_SAMPLE, "application/gpx+xml")},
    )

    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["success"] is True
    assert data["format"] == "gpx"
    assert data["count"] == 2
    assert len(data["points"]) == 2
    assert data["points"][0]["lat"] == pytest.approx(54.190061)
    assert data["points"][0]["lng"] == pytest.approx(45.170224)
    assert data["total_distance_km"] > 0


def test_parse_tcx_upload(client, register_user):
    _, headers = register_user()
    resp = client.post(
        "/routes/parse",
        headers=headers,
        files={"file": ("walk.tcx", TCX_SAMPLE, "application/xml")},
    )

    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["format"] == "tcx"
    assert data["count"] == 2
    assert data["total_distance_km"] > 600  # Москва–СПб ~634 км


def test_parse_kml_upload(client, register_user):
    _, headers = register_user()
    resp = client.post(
        "/routes/parse",
        headers=headers,
        files={"file": ("walk.kml", KML_SAMPLE, "application/vnd.google-earth.kml+xml")},
    )

    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["format"] == "kml"
    assert data["points"][0]["lat"] == pytest.approx(55.7558)
    assert data["points"][0]["lng"] == pytest.approx(37.6173)


def test_parse_route_unknown_extension_returns_400(client, register_user):
    _, headers = register_user()
    resp = client.post(
        "/routes/parse",
        headers=headers,
        files={"file": ("walk.txt", GPX_SAMPLE, "text/plain")},
    )

    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "ERR_ROUTE_UNSUPPORTED"


def test_parse_route_malformed_xml_returns_400(client, register_user):
    _, headers = register_user()
    resp = client.post(
        "/routes/parse",
        headers=headers,
        files={"file": ("broken.gpx", "<gpx><trk>", "application/xml")},
    )

    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "ERR_ROUTE_PARSING"


def test_parse_route_empty_track_returns_400(client, register_user):
    _, headers = register_user()
    resp = client.post(
        "/routes/parse",
        headers=headers,
        files={"file": ("empty.gpx", '<gpx version="1.1"></gpx>', "application/xml")},
    )

    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "ERR_ROUTE_EMPTY"


def test_parse_route_requires_auth(client):
    resp = client.post(
        "/routes/parse",
        files={"file": ("walk.gpx", GPX_SAMPLE, "application/gpx+xml")},
    )
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "ERR_UNAUTHORIZED"


def test_parse_route_too_large_returns_413(client, register_user, monkeypatch):
    import api.main as main_module

    monkeypatch.setattr(main_module, "MAX_ROUTE_FILE_BYTES", 16)
    _, headers = register_user()
    resp = client.post(
        "/routes/parse",
        headers=headers,
        files={"file": ("walk.gpx", GPX_SAMPLE, "application/gpx+xml")},
    )

    assert resp.status_code == 413
    assert resp.json()["error"]["code"] == "ERR_VALIDATION"


def test_parse_route_empty_file_returns_400(client, register_user):
    _, headers = register_user()
    resp = client.post(
        "/routes/parse",
        headers=headers,
        files={"file": ("walk.gpx", b"", "application/gpx+xml")},
    )
    assert resp.status_code == 400
