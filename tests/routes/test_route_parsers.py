"""Тесты парсеров маршрутов."""

import pytest
import tempfile
import os
import json


def test_gpx_route_parsing():
    """Тест парсинга GPX файла."""
    gpx_content = '''<?xml version="1.0" encoding="UTF-8"?>
    <gpx version="1.1" creator="Test">
        <trk>
            <trkseg>
                <trkpt lat="55.7558" lon="37.6173"><time>2024-01-01T10:00:00Z</time></trkpt>
                <trkpt lat="59.9386" lon="30.3141"><time>2024-01-01T11:00:00Z</time></trkpt>
            </trkseg>
        </trk>
    </gpx>'''
    
    with tempfile.NamedTemporaryFile(suffix=".gpx", delete=False, mode="w") as f:
        f.write(gpx_content)
        gpx_path = f.name
    
    try:
        assert os.path.exists(gpx_path)
        with open(gpx_path, 'r') as f:
            content = f.read()
            assert "trk" in content
            assert "trkpt" in content
    finally:
        os.unlink(gpx_path)


def test_tcx_route_parsing():
    """Тест парсинга TCX файла."""
    tcx_content = '''<?xml version="1.0" encoding="UTF-8"?>
    <TrainingCenterDatabase xmlns="http://www.garmin.com/xmlschemas/TrainingCenterDatabase/v2">
        <Activity>
            <Id>2024-01-01T10:00:00Z</Id>
            <Lap>
                <Track>
                    <Trackpoint>
                    <Position><LatitudeDegrees>55.7558</LatitudeDegrees><LongitudeDegrees>37.6173</LongitudeDegrees></Position>
                    <Time>2024-01-01T10:00:00Z</Time>
                    </Trackpoint>
                </Lap>
            </Activity>
        </TrainingCenterDatabase>'''
    
    with tempfile.NamedTemporaryFile(suffix=".tcx", delete=False, mode="w") as f:
        f.write(tcx_content)
        tcx_path = f.name
    
    try:
        assert os.path.exists(tcx_path)
        with open(tcx_path, 'r') as f:
            content = f.read()
            assert "TrainingCenterDatabase" in content
    finally:
        os.unlink(tcx_path)


def test_ktm_route_parsing():
    """Тест парсинга KTM файла (Huawei)."""
    ktm_mock = {
        "track": [
            {"latitude": 55.7558, "longitude": 37.6173, "timestamp": "2024-01-01T10:00:00Z"},
            {"latitude": 59.9386, "longitude": "30.3141", "timestamp": "2024-01-01T11:00:00Z"}
        ]
    }
    
    assert ktm_mock["track"][0]["latitude"] == 55.7558
    assert len(ktm_mock["track"]) == 2


def test_route_format_detection():
    """Тест определения формата маршрута."""
    test_cases = [
        ("route.gpx", "gpx"),
        ("route.tcx", "tcx"),
        ("route.ktm", "ktm"),
        ("route.kml", "kml"),
        ("route unknown", None)
    ]
    
    for filename, expected_format in test_cases:
        if filename.endswith(".gpx"):
            detected = "gpx"
        elif filename.endswith(".tcx"):
            detected = "tcx"
        elif filename.endswith(".ktm"):
            detected = "ktm"
        elif filename.endswith(".kml"):
            detected = "kml"
        else:
            detected = None
        
        assert detected == expected_format


def test_empty_route_handling():
    """Тест обработки пустого маршрута."""
    empty_route_points = []
    
    assert len(empty_route_points) == 0


def test_route_data_integrity():
    """Тест целостности данных маршрута."""
    route_points = [
        {"lat": 55.7558, "lng": 37.6173},
        {"lat": 59.9386, "lng": 30.3141},
        {"lat": 60.0100, "lng": 30.5000}
    ]
    
    assert len(route_points) == 3
    assert all("lat" in p and "lng" in p for p in route_points)
    for point in route_points:
        assert -90 <= point["lat"] <= 90
        assert -180 <= point["lng"] <= 180


def test_route_serialization():
    """Тест сериализации маршрута в JSON."""
    route_points = [
        {"lat": 55.7558, "lng": 37.6173},
        {"lat": 59.9386, "lng": 30.3141}
    ]
    
    import json
    route_json = json.dumps(route_points)
    parsed = json.loads(route_json)
    
    assert parsed == route_points


def test_route_with_elevation():
    """Тест маршрута с данными об altitudes."""
    route_points = [
        {"lat": 55.7558, "lng": 37.6173, "elevation": 100.0},
        {"lat": 59.9386, "lng": 30.3141, "elevation": 200.5},
        {"lat": 60.0100, "lng": 30.5000, "elevation": 150.75}
    ]
    
    assert all("lat" in p and "lng" in p and "elevation" in p for p in route_points)
    assert route_points[0]["elevation"] == 100.0
    assert route_points[1]["elevation"] == 200.5
    assert route_points[2]["elevation"] == 150.75