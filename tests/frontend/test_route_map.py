"""Автотесты нового функционала карты: маршрут, км-отметки, парсинг route_json.

Покрывают модуль core/route_map.py, вынесенный из Streamlit-прототипа:
- haversine (расчёт расстояний);
- parse_route_points (устойчивый разбор route_json);
- build_km_markers (не более одной отметки на каждый километр);
- km_marker_html (зелёный круг с подписью внутри);
- draw_route (линия, старт/финиш, кружки км только при show_points=True).
"""

import json

import pytest

folium = pytest.importorskip("folium")

from core.route_map import (
    KM_MARKER_COLOR,
    build_km_markers,
    draw_route,
    haversine,
    km_marker_html,
    parse_route_points,
)

# Вдоль экватора: 1 градус долготы ~ 111 194.9 м
KM_IN_DEG_LNG = 1000.0 / 111194.9


def _equator_points(total_km, step_km=0.05):
    """Точки трека вдоль экватора с шагом step_km (для предсказуемых км)."""
    n = int(round(total_km / step_km)) + 1
    return [
        {"lat": 0.0, "lng": round(i * step_km * KM_IN_DEG_LNG, 6)}
        for i in range(n)
    ]


def _div_markers(m):
    return [
        c
        for c in m._children.values()
        if isinstance(c, folium.Marker) and isinstance(c.icon, folium.DivIcon)
    ]


def _icon_markers(m):
    return [
        c
        for c in m._children.values()
        if isinstance(c, folium.Marker) and isinstance(c.icon, folium.Icon)
    ]


def _polylines(m):
    return [c for c in m._children.values() if isinstance(c, folium.PolyLine)]


# ============ haversine ============


def test_haversine_zero_for_same_point():
    assert haversine(54.19, 45.17, 54.19, 45.17) == pytest.approx(0.0, abs=1e-6)


def test_haversine_moscow_spb():
    """Москва -> Санкт-Петербург ~ 634 км (с допуском 2%)."""
    dist_km = haversine(55.7558, 37.6173, 59.9386, 30.3141) / 1000.0
    assert dist_km == pytest.approx(634.0, rel=0.02)


def test_haversine_is_symmetric():
    a = haversine(0.0, 0.0, 0.0, 1.0)
    b = haversine(0.0, 1.0, 0.0, 0.0)
    assert a == pytest.approx(b)


def test_haversine_one_km_on_equator():
    assert haversine(0.0, 0.0, 0.0, KM_IN_DEG_LNG) == pytest.approx(1000.0, abs=1.0)


# ============ parse_route_points ============


def test_parse_route_points_from_json_string():
    raw = json.dumps([{"lat": 54.19, "lng": 45.17}, {"lat": 54.15, "lng": 45.12}])
    assert parse_route_points(raw) == [[54.19, 45.17], [54.15, 45.12]]


def test_parse_route_points_from_list():
    assert parse_route_points([{"lat": 1, "lng": 2}]) == [[1.0, 2.0]]


@pytest.mark.parametrize(
    "bad",
    [
        None,
        "",
        "not json",
        "{}",
        "123",
        [],
        [1, 2, 3],
        [{"lat": 1}],
        [{"lat": None, "lng": 2}],
        [{"lat": "x", "lng": 2}],
    ],
)
def test_parse_route_points_invalid_returns_empty(bad):
    assert parse_route_points(bad) == []


def test_parse_route_points_skips_bad_items_keeps_valid():
    data = [
        {"lat": 1.0, "lng": 2.0},
        {"lat": None, "lng": 3.0},
        "junk",
        {"lat": 4.0, "lng": 5.0},
    ]
    assert parse_route_points(data) == [[1.0, 2.0], [4.0, 5.0]]


# ============ build_km_markers ============


def test_build_km_markers_one_per_km():
    latlngs = [[p["lat"], p["lng"]] for p in _equator_points(3.2, step_km=0.05)]
    markers = build_km_markers(latlngs)
    assert [m["km"] for m in markers] == [1, 2, 3]
    indexes = [m["index"] for m in markers]
    assert indexes == sorted(set(indexes))


def test_build_km_markers_dense_points_do_not_duplicate():
    """Много точек на километр -> всё равно одна отметка на км."""
    # 100 точек с шагом ~11 м: ~1.1 км пути -> ровно одна отметка
    latlngs = [[0.0, i * 0.0001] for i in range(100)]
    markers = build_km_markers(latlngs)
    assert [m["km"] for m in markers] == [1]


def test_build_km_markers_short_route_has_no_markers():
    # ~545 м пути -> ни одного полного километра
    latlngs = [[0.0, i * 0.0001] for i in range(50)]
    assert build_km_markers(latlngs) == []


def test_build_km_markers_requires_two_points():
    assert build_km_markers([]) == []
    assert build_km_markers([[0.0, 0.0]]) == []


def test_build_km_markers_sparse_jump_emits_single_marker_with_last_km():
    """Один сегмент ~3.9 км: одна отметка с последним пройденным км."""
    markers = build_km_markers([[0.0, 0.0], [0.0, 0.035]])
    assert len(markers) == 1
    assert markers[0]["km"] == 3
    assert markers[0]["index"] == 1


def test_build_km_markers_invalid_step_raises():
    with pytest.raises(ValueError):
        build_km_markers([[0.0, 0.0], [0.0, 0.02]], step_m=0)


# ============ km_marker_html ============


def test_km_marker_html_is_green_circle_with_label_inside():
    html = km_marker_html("5км")
    assert "5км" in html
    assert "border-radius:50%" in html
    assert KM_MARKER_COLOR in html
    assert "width:36px" in html
    assert "height:36px" in html
    assert html.index("5км") > html.index("background:")


# ============ draw_route ============


def test_draw_route_returns_false_for_empty_or_invalid_route():
    m = folium.Map(location=[0.0, 0.0], zoom_start=5)
    assert draw_route(m, None, show_points=True) is False
    assert draw_route(m, "broken", show_points=True) is False
    assert draw_route(m, "[]", show_points=True) is False
    assert _polylines(m) == []
    assert _div_markers(m) == []
    assert _icon_markers(m) == []


def test_draw_route_without_points_draws_line_and_endpoints_only():
    route = json.dumps(_equator_points(2.4, step_km=0.05))
    m = folium.Map(location=[55.7, 37.6], zoom_start=6)

    assert draw_route(m, route, show_points=False) is True

    assert len(_polylines(m)) == 1
    assert _div_markers(m) == []
    icon_markers = _icon_markers(m)
    assert len(icon_markers) == 2  # Старт + Финиш
    colors = {c.icon.options.get("marker_color") for c in icon_markers}
    assert colors == {"green", "red"}


def test_draw_route_with_points_draws_one_km_circle_per_km():
    route = json.dumps(_equator_points(3.2, step_km=0.05))
    m = folium.Map(location=[55.7, 37.6], zoom_start=6)

    assert draw_route(m, route, show_points=True) is True

    divs = _div_markers(m)
    assert len(divs) == 3  # ровно 1, 2, 3 км — не больше одной на км
    htmls = [c.icon.options["html"] for c in divs]
    for km in (1, 2, 3):
        assert any(f"{km}км</div>" in h for h in htmls)
    for h in htmls:
        assert KM_MARKER_COLOR in h
        assert "border-radius:50%" in h
    assert len(_icon_markers(m)) == 2  # Старт + Финиш


def test_draw_route_accepts_list_and_json_string():
    pts = [{"lat": 0.0, "lng": 0.0}, {"lat": 0.0, "lng": 0.02}]
    m1 = folium.Map(location=[0.0, 0.0], zoom_start=5)
    m2 = folium.Map(location=[0.0, 0.0], zoom_start=5)
    assert draw_route(m1, pts, show_points=False) is True
    assert draw_route(m2, json.dumps(pts), show_points=False) is True
    assert len(_polylines(m1)) == len(_polylines(m2)) == 1


def test_draw_route_centers_map_on_route_start():
    route = json.dumps(_equator_points(1.5, step_km=0.05))
    m = folium.Map(location=[55.7, 37.6], zoom_start=6)
    draw_route(m, route, show_points=False)
    assert m.location == [0.0, 0.0]
