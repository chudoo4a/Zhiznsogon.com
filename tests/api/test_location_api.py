import uuid
from datetime import datetime, timedelta, timezone


def _register(client, suffix: str = "loc"):
    uname = f"{suffix}_{uuid.uuid4().hex[:8]}"
    r = client.post('/auth/register', json={'email': f'{uname}@ex.com', 'username': uname, 'password': 'testpass123', 'display_name': 'Loc'})
    assert r.status_code == 200, r.text
    token = r.json()['access_token']
    return {'Authorization': f'Bearer {token}'}


def _iso(minutes_ago: int = 0) -> str:
    dt = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=minutes_ago)
    return dt.replace(tzinfo=timezone.utc).isoformat().replace('+00:00', 'Z')


def test_location_settings_and_batch_and_latest(client):
    h = _register(client)

    r = client.get('/location/settings', headers=h)
    assert r.status_code == 200
    assert r.json()['settings']['sharing_enabled'] is False

    r = client.patch('/location/settings', headers=h, json={'sharing_enabled': True, 'mode': 'manual', 'visibility': 'public', 'interval_minutes': 15})
    assert r.status_code == 200
    s = r.json()['settings']
    assert s['sharing_enabled'] is True
    assert s['visibility'] == 'public'
    assert s['interval_minutes'] == 15
    assert s['updated_at'].endswith('Z')

    r = client.post('/location/batch', headers=h, json={
        'device_id': 'dev1',
        'points': [
            {'client_point_id': 'p1', 'lat': 55.75, 'lng': 37.61, 'recorded_at': _iso(5), 'source': 'android', 'mode': 'manual'},
            {'client_point_id': 'p2', 'lat': 55.76, 'lng': 37.62, 'recorded_at': _iso(1), 'source': 'android', 'mode': 'manual'},
        ]
    })
    assert r.status_code == 200
    body = r.json()
    assert body['accepted'] == 2
    assert body['duplicates'] == 0
    assert body['rejected'] == 0
    assert body['last_received_at'].endswith('Z')

    # duplicate resend
    r = client.post('/location/batch', headers=h, json={
        'device_id': 'dev1',
        'points': [{'client_point_id': 'p2', 'lat': 55.76, 'lng': 37.62, 'recorded_at': _iso(1)}]
    })
    assert r.status_code == 200
    assert r.json()['accepted'] == 0
    assert r.json()['duplicates'] == 1

    r = client.get('/location/me/latest', headers=h)
    assert r.status_code == 200
    point = r.json()['point']
    assert point is not None
    assert point['lat'] == 55.76
    assert point['lng'] == 37.62
    assert point['recorded_at'].endswith('Z')

    r = client.get('/location/live', headers=h)
    assert r.status_code == 200
    items = r.json()['items']
    assert any(it['lat'] == 55.76 for it in items)


def test_location_batch_requires_auth(client):
    r = client.post('/location/batch', json={'device_id': 'dev1', 'points': [{'client_point_id': 'p1', 'lat': 1.0, 'lng': 2.0, 'recorded_at': _iso(1)}]})
    assert r.status_code in (401, 403)


def test_location_live_hides_private_users(client):
    owner = _register(client, 'owner')
    other = _register(client, 'other')

    client.patch('/location/settings', headers=owner, json={'sharing_enabled': True, 'visibility': 'public', 'mode': 'manual'})
    client.post('/location/batch', headers=owner, json={'device_id': 'd1', 'points': [{'client_point_id': 'p1', 'lat': 10.0, 'lng': 10.0, 'recorded_at': _iso(1)}]})

    client.patch('/location/settings', headers=other, json={'sharing_enabled': True, 'visibility': 'private', 'mode': 'manual'})
    client.post('/location/batch', headers=other, json={'device_id': 'd2', 'points': [{'client_point_id': 'p2', 'lat': 20.0, 'lng': 20.0, 'recorded_at': _iso(1)}]})

    r = client.get('/location/live', headers=other)
    assert r.status_code == 200
    items = r.json()['items']
    lats = [it['lat'] for it in items]
    assert 20.0 in lats  # self visible
    assert 10.0 in lats  # public visible


def test_location_batch_rejects_future_point_and_keeps_valid(client):
    h = _register(client)
    future = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat().replace('+00:00', 'Z')
    r = client.post('/location/batch', headers=h, json={
        'device_id': 'dev1',
        'points': [
            {'client_point_id': 'good', 'lat': 55.0, 'lng': 37.0, 'recorded_at': _iso(1)},
            {'client_point_id': 'future', 'lat': 56.0, 'lng': 38.0, 'recorded_at': future},
        ],
    })
    assert r.status_code == 200
    body = r.json()
    assert body['accepted'] == 1
    assert body['rejected'] == 1
    assert body['rejected_ids'] == ['future']

    latest = client.get('/location/me/latest', headers=h).json()['point']
    assert latest is not None
    assert latest['lat'] == 55.0


def test_location_live_self_visible_without_settings_row(client):
    h = _register(client)
    client.post('/location/batch', headers=h, json={
        'device_id': 'dev1',
        'points': [{'client_point_id': 'p1', 'lat': 33.0, 'lng': 44.0, 'recorded_at': _iso(1)}],
    })
    r = client.get('/location/live', headers=h)
    assert r.status_code == 200
    assert any(it['lat'] == 33.0 for it in r.json()['items'])

    # Another user must not see private-default point.
    other = _register(client, 'other2')
    r2 = client.get('/location/live', headers=other)
    assert r2.status_code == 200
    assert all(it['lat'] != 33.0 for it in r2.json()['items'])


def test_location_live_excludes_old_points(client):
    h = _register(client)
    old_iso = _iso(60 * 48)  # 48 hours ago
    r = client.post('/location/batch', headers=h, json={
        'device_id': 'dev1',
        'points': [{'client_point_id': 'old', 'lat': 77.0, 'lng': 88.0, 'recorded_at': old_iso}],
    })
    assert r.status_code == 200
    assert r.json()['accepted'] == 1

    live = client.get('/location/live', headers=h)
    assert live.status_code == 200
    assert all(it['lat'] != 77.0 for it in live.json()['items'])

    latest = client.get('/location/me/latest', headers=h).json()['point']
    assert latest is not None
    assert latest['lat'] == 77.0
    assert latest['is_stale'] is True


def test_location_batch_per_user_rate_limit(client, monkeypatch):
    import api.routers.location as loc_router

    monkeypatch.setattr(loc_router, "location_rate_limit_per_minute", lambda: 1)
    h = _register(client, "rl")
    payload = {'device_id': 'dev1', 'points': [{'client_point_id': 'p1', 'lat': 1.0, 'lng': 2.0, 'recorded_at': _iso(1)}]}
    r1 = client.post('/location/batch', headers=h, json=payload)
    assert r1.status_code == 200
    payload['points'][0]['client_point_id'] = 'p2'
    r2 = client.post('/location/batch', headers=h, json=payload)
    assert r2.status_code == 429
    assert r2.json()['error']['code'] == 'ERR_RATE_LIMITED'
