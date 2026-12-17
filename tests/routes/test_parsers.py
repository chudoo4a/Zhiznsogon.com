"""Юнит-тесты парсеров маршрутов GPX / TCX / KML."""

import pytest

from core.error_handling import ErrorCodes, ParsingError, RouteError, TravelError
from routes.parsers import (
    detect_route_format,
    parse_gpx,
    parse_kml,
    parse_route,
    parse_tcx,
)

GPX_SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1">
  <trk>
    <trkseg>
      <trkpt lat="54.190061" lon="45.170224">
        <ele>150.5</ele>
        <time>2026-12-12T09:00:00Z</time>
      </trkpt>
      <trkpt lat="54.149532" lon="45.124563">
        <ele>120</ele>
      </trkpt>
    </trkseg>
  </trk>
</gpx>
"""

TCX_SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<TrainingCenterDatabase xmlns="http://www.garmin.com/xmlschemas/TrainingCenterDatabase/v2">
  <Activity>
    <Lap>
      <Track>
        <Trackpoint>
          <Time>2026-12-12T09:00:00Z</Time>
          <Position>
            <LatitudeDegrees>55.7558</LatitudeDegrees>
            <LongitudeDegrees>37.6173</LongitudeDegrees>
          </Position>
          <AltitudeMeters>180.0</AltitudeMeters>
        </Trackpoint>
        <Trackpoint>
          <Time>2026-12-12T09:01:00Z</Time>
        </Trackpoint>
        <Trackpoint>
          <Position>
            <LatitudeDegrees>59.9386</LatitudeDegrees>
            <LongitudeDegrees>30.3141</LongitudeDegrees>
          </Position>
        </Trackpoint>
      </Track>
    </Lap>
  </Activity>
</TrainingCenterDatabase>
"""

KML_SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
  <Document>
    <Placemark>
      <LineString>
        <coordinates>
          37.6173,55.7558,150.0
          30.3141,59.9386
        </coordinates>
      </LineString>
    </Placemark>
  </Document>
</kml>
"""


def test_detect_route_format():
    assert detect_route_format("walk.gpx") == "gpx"
    assert detect_route_format("WALK.GPX") == "gpx"
    assert detect_route_format("track.tcx") == "tcx"
    assert detect_route_format("path.KML") == "kml"
    assert detect_route_format("route.txt") is None
    assert detect_route_format("") is None
    assert detect_route_format(None) is None


def test_parse_gpx_with_namespace_elevation_and_time():
    points = parse_gpx(GPX_SAMPLE)

    assert len(points) == 2
    assert points[0]["lat"] == pytest.approx(54.190061)
    assert points[0]["lng"] == pytest.approx(45.170224)
    assert points[0]["elevation"] == pytest.approx(150.5)
    assert points[0]["time"].startswith("2026-12-12T09:00:00")
    assert points[1]["lat"] == pytest.approx(54.149532)
    assert points[1]["elevation"] == pytest.approx(120.0)
    assert "time" not in points[1]


def test_parse_gpx_accepts_bytes():
    points = parse_gpx(GPX_SAMPLE.encode("utf-8"))
    assert len(points) == 2


def test_parse_gpx_route_waypoints():
    content = """<gpx xmlns="http://www.topografix.com/GPX/1/1">
      <rte><rtept lat="1.5" lon="2.5"/></rte>
    </gpx>"""
    points = parse_gpx(content)
    assert points == [{"lat": 1.5, "lng": 2.5}]


def test_parse_tcx():
    points = parse_tcx(TCX_SAMPLE)

    # Trackpoint без Position пропущен
    assert len(points) == 2
    assert points[0]["lat"] == pytest.approx(55.7558)
    assert points[0]["lng"] == pytest.approx(37.6173)
    assert points[0]["elevation"] == pytest.approx(180.0)
    assert points[0]["time"].startswith("2026-12-12T09:00:00")
    assert points[1]["lat"] == pytest.approx(59.9386)
    assert points[1]["lng"] == pytest.approx(30.3141)


def test_parse_kml():
    points = parse_kml(KML_SAMPLE)

    assert len(points) == 2
    # KML хранит lon,lat[,alt] — парсер возвращает lat,lng
    assert points[0]["lat"] == pytest.approx(55.7558)
    assert points[0]["lng"] == pytest.approx(37.6173)
    assert points[0]["elevation"] == pytest.approx(150.0)
    assert points[1]["lat"] == pytest.approx(59.9386)
    assert points[1]["lng"] == pytest.approx(30.3141)
    assert "elevation" not in points[1]


def test_parse_route_dispatches_by_format():
    assert len(parse_route(GPX_SAMPLE, "GPX")) == 2
    assert len(parse_route(TCX_SAMPLE.encode(), "tcx")) == 2
    assert len(parse_route(KML_SAMPLE, ".kml")) == 2


def test_parse_route_unsupported_format_raises():
    with pytest.raises(TravelError) as exc_info:
        parse_route(GPX_SAMPLE, "txt")
    assert exc_info.value.code == ErrorCodes.FORMAT_UNSUPPORTED
    assert exc_info.value.status == 400


@pytest.mark.parametrize(
    "bad_xml",
    [
        "<gpx><trk>",
        "",
        "not xml at all",
        '<?xml version="1.0"?><!DOCTYPE gpx [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><gpx/>',
    ],
)
def test_malformed_or_unsafe_xml_raises_parsing_error(bad_xml):
    with pytest.raises(ParsingError) as exc_info:
        parse_gpx(bad_xml)
    assert exc_info.value.code == ErrorCodes.PARSING_FAILED
    assert exc_info.value.status == 400


def test_empty_tracks_raise_route_error():
    with pytest.raises(RouteError) as gpx_exc:
        parse_gpx('<gpx version="1.1"></gpx>')
    assert gpx_exc.value.code == ErrorCodes.EMPTY_ROUTE

    with pytest.raises(RouteError):
        parse_tcx('<TrainingCenterDatabase></TrainingCenterDatabase>')

    with pytest.raises(RouteError):
        parse_kml('<kml><Document></Document></kml>')


def test_invalid_coordinates_raise_parsing_error():
    with pytest.raises(ParsingError):
        parse_gpx('<gpx><trk><trkseg><trkpt lat="91" lon="0"/></trkseg></trk></gpx>')
    with pytest.raises(ParsingError):
        parse_gpx('<gpx><trk><trkseg><trkpt lat="abc" lon="0"/></trkseg></trk></gpx>')
    with pytest.raises(ParsingError):
        parse_kml("<kml><Document><LineString><coordinates>37.6</coordinates></LineString></Document></kml>")


def test_gpx_missing_lat_lon_attribute_raises():
    with pytest.raises(ParsingError):
        parse_gpx('<gpx><trk><trkseg><trkpt lat="10"/></trkseg></trk></gpx>')
