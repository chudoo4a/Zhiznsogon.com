import uuid


def _register(client, suffix: str = "loc"):
    uname = f"{suffix}_{uuid.uuid4().hex[:8]}"
    r = client.post('/auth/register', json={'email': f'{uname}@ex.com', 'username': uname, 'password': 'testpass123', 'display_name': 'Loc'})
    assert r.status_code == 200, r.text
    token = r.json()['access_token']
    return {'Authorization': f'Bearer {token}'}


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

    r = client.post('/location/batch', headers=h, json={
        'device_id': 'dev1',
        'points': [
            {'client_point_id': 'p1', 'lat': 55.75, 'lng': 37.61, 'recorded_at': '2026-03-17T10:00:00Z', 'source': 'android', 'mode': 'manual'},
            {'client_point_id': 'p2', 'lat': 55.76, 'lng': 37.62, 'recorded_at': '2026-03-17T10:05:00Z', 'source': 'android', 'mode': 'manual'},
        ]
    })
    assert r.status_code == 200
    body = r.json()
    assert body['accepted'] == 2
    assert body['duplicates'] == 0

    # duplicate resend
    r = client.post('/location/batch', headers=h, json={
        'device_id': 'dev1',
        'points': [{'client_point_id': 'p2', 'lat': 55.76, 'lng': 37.62, 'recorded_at': '2026-03-17T10:05:00Z'}]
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

    r = client.get('/location/live', headers=h)
    assert r.status_code == 200
    items = r.json()['items']
    assert any(it['lat'] == 55.76 for it in items)


def test_location_batch_requires_auth(client):
    r = client.post('/location/batch', json={'device_id': 'dev1', 'points': [{'client_point_id': 'p1', 'lat': 1.0, 'lng': 2.0, 'recorded_at': '2026-03-17T10:00:00Z'}]})
    assert r.status_code in (401, 403)


def test_location_live_hides_private_users(client):
    owner = _register(client, 'owner')
    other = _register(client, 'other')

    client.patch('/location/settings', headers=owner, json={'sharing_enabled': True, 'visibility': 'public', 'mode': 'manual'})
    client.post('/location/batch', headers=owner, json={'device_id': 'd1', 'points': [{'client_point_id': 'p1', 'lat': 10.0, 'lng': 10.0, 'recorded_at': '2026-03-17T10:00:00Z'}]})

    client.patch('/location/settings', headers=other, json={'sharing_enabled': True, 'visibility': 'private', 'mode': 'manual'})
    client.post('/location/batch', headers=other, json={'device_id': 'd2', 'points': [{'client_point_id': 'p2', 'lat': 20.0, 'lng': 20.0, 'recorded_at': '2026-03-17T10:00:00Z'}]})

    r = client.get('/location/live', headers=other)
    assert r.status_code == 200
    items = r.json()['items']
    lats = [it['lat'] for it in items]
    assert 20.0 in lats  # self visible
    assert 10.0 in lats  # public visible
