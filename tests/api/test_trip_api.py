

def test_update_trip_preserves_original_route_and_metadata(client, register_user):
    _, headers = register_user("routekeep")
    route = [
        {"lat": 55.0, "lng": 37.0, "elevation": 120.5, "time": "2026-01-01T10:00:00Z"},
        {"lat": 55.1, "lng": 37.1, "elevation": 130.0, "time": "2026-01-01T10:05:00Z"},
    ]
    r = client.post("/trips", headers=headers, json={"name": "R", "description": "", "route_points": route, "route_format": "kml"})
    assert r.status_code == 200
    trip = r.json()["trip"]
    assert trip["route_format"] == "kml"
    assert trip["original_route_json"] is not None

    # edit route (simulate simplification) - original should remain
    simplified = [{"lat": 55.0, "lng": 37.0}, {"lat": 55.1, "lng": 37.1}]
    r2 = client.put(f"/trips/{trip['id']}", headers=headers, json={"route_points": simplified, "route_format": "kml"})
    assert r2.status_code == 200
    updated = r2.json()["trip"]
    import json
    orig = json.loads(updated["original_route_json"])
    assert len(orig) == 2
    assert orig[0]["elevation"] == 120.5
    assert orig[0]["time"] == "2026-01-01T10:00:00Z"
    cur = json.loads(updated["route_json"])
    assert len(cur) == 2
    assert "elevation" not in cur[0] or cur[0].get("elevation") is None


def test_update_trip_rejects_stale_expected_updated_at(client, register_user):
    _, headers = register_user("owner_opt", "owner_opt@example.com")
    r = client.post("/trips", headers=headers, json={"name": "Opt", "route_points": [{"lat": 1, "lng": 2}, {"lat": 3, "lng": 4}]})
    assert r.status_code == 200
    trip = r.json()["trip"]
    trip_id = trip["id"]
    stale = "2000-01-01T00:00:00"

    bad = client.put(f"/trips/{trip_id}", headers=headers, json={"name": "New", "expected_updated_at": stale})
    assert bad.status_code == 409

    ok = client.put(f"/trips/{trip_id}", headers=headers, json={"name": "New2", "expected_updated_at": trip["updated_at"]})
    assert ok.status_code == 200
