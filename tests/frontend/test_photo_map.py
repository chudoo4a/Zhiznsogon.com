"""Тесты меток фото на folium-карте: превью в метке и изображение в попапе."""

import pytest

folium = pytest.importorskip("folium")

from core.photo_map import (
    PHOTO_MARKER_SIZE_PX,
    add_photo_markers,
    photo_marker_html,
    photo_popup_html,
)

FAKE_URI = "data:image/jpeg;base64,AAAA"


def _photo_markers(m):
    return [c for c in m._children.values() if isinstance(c, folium.Marker)]


def _child(marker, kind):
    return next((c for c in marker._children.values() if isinstance(c, kind)), None)


def test_photo_marker_html_contains_circular_thumbnail():
    html = photo_marker_html(FAKE_URI, size=48)

    assert "<img" in html
    assert f'src="{FAKE_URI}"' in html
    assert "border-radius:50%" in html
    assert "width:48px" in html
    assert "height:48px" in html
    assert "object-fit:cover" in html


def test_photo_marker_html_fallback_without_thumbnail():
    html = photo_marker_html(None)
    assert "<img" not in html
    assert "📷" in html
    # Подозрительные/не-data-URI значения не вставляются в HTML.
    assert "<img" not in photo_marker_html('data:image/jpeg;base64," onerror="x')
    assert "<img" not in photo_marker_html("javascript:alert(1)")


def test_photo_popup_html_shows_image_name_and_coords():
    html = photo_popup_html(FAKE_URI, "photo.jpg", 54.171947, 45.190834)

    assert "<img" in html
    assert f'src="{FAKE_URI}"' in html
    assert "photo.jpg" in html
    assert "54.17195, 45.19083" in html
    assert "word-break:break-word" in html


def test_photo_popup_html_escapes_file_name():
    html = photo_popup_html(FAKE_URI, '<script>alert("x")</script>', 0, 0)

    assert "<script>" not in html
    assert "&lt;script&gt;" in html


def test_photo_popup_html_without_thumbnail_shows_placeholder():
    html = photo_popup_html(None, "photo.jpg", 1.0, 2.0)

    assert "<img" not in html
    assert "📷" in html
    assert "photo.jpg" in html


def test_add_photo_markers_uses_thumbnail_marker_and_popup_image():
    m = folium.Map(location=[0, 0], zoom_start=5)
    media = [
        {
            "id": "m1",
            "file_name": "geotagged.jpg",
            "coordinate_lat": 54.171947,
            "coordinate_lng": 45.190834,
        },
        {"id": "m2", "file_name": "no-gps.jpg", "coordinate_lat": None, "coordinate_lng": None},
    ]

    added = add_photo_markers(m, media, lambda item: FAKE_URI)

    assert added == 1
    markers = _photo_markers(m)
    assert len(markers) == 1
    marker = markers[0]
    assert marker.location == [54.171947, 45.190834]
    assert isinstance(marker.icon, folium.DivIcon)
    assert marker.icon.options.get("class") == "photo-marker-icon" or "photo-marker-icon" in str(marker.icon.options)
    assert marker.icon.options["icon_size"] == (
        PHOTO_MARKER_SIZE_PX,
        PHOTO_MARKER_SIZE_PX,
    )
    assert FAKE_URI in marker.icon.options["html"]
    tooltip = _child(marker, folium.Tooltip)
    assert tooltip is not None
    assert "geotagged.jpg" in tooltip.text
    popup = _child(marker, folium.Popup)
    assert popup is not None
    assert FAKE_URI in popup.html.render()


def test_add_photo_markers_rendered_map_has_popup_image():
    m = folium.Map(location=[0, 0], zoom_start=5)
    add_photo_markers(
        m,
        [{"file_name": "pic.jpg", "coordinate_lat": 10.0, "coordinate_lng": 20.0}],
        lambda item: FAKE_URI,
        popup_max_width=200,
    )

    rendered = m.get_root().render()
    assert FAKE_URI in rendered
    assert "pic.jpg" in rendered


def test_add_photo_markers_fallback_icon_when_no_thumbnail():
    m = folium.Map(location=[0, 0], zoom_start=5)
    added = add_photo_markers(
        m,
        [{"file_name": "pic.jpg", "coordinate_lat": 10.0, "coordinate_lng": 20.0}],
        lambda item: None,
    )

    assert added == 1
    marker = _photo_markers(m)[0]
    assert isinstance(marker.icon, folium.Icon)
    assert marker.icon.options.get("marker_color") == "purple"
    popup = _child(marker, folium.Popup)
    assert popup is not None
    assert "pic.jpg" in popup.html.render()


def test_add_photo_markers_skips_invalid_coordinates_and_provider_errors():
    m = folium.Map(location=[0, 0], zoom_start=5)
    media = [
        {"file_name": "bad-lat.jpg", "coordinate_lat": "abc", "coordinate_lng": 1.0},
        {"file_name": "no-lng.jpg", "coordinate_lat": 1.0, "coordinate_lng": None},
        {"file_name": "ok.jpg", "coordinate_lat": 1.0, "coordinate_lng": 2.0},
    ]

    def provider(item):
        raise RuntimeError("thumbnail failed")

    added = add_photo_markers(m, media, provider)

    assert added == 1
    assert len(_photo_markers(m)) == 1


def test_add_photo_markers_empty_returns_zero():
    m = folium.Map(location=[0, 0], zoom_start=5)
    assert add_photo_markers(m, [], lambda item: FAKE_URI) == 0
    assert add_photo_markers(m, None, lambda item: FAKE_URI) == 0
