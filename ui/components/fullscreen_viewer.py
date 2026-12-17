"""Простой полноэкранный оверлей для просмотра изображения (HTML/JS)."""

from __future__ import annotations

import base64

import streamlit as st


def show_fullscreen_image_overlay(image_bytes: bytes, title: str = "Фото") -> None:
    """Показать изображение в полноэкранном оверлее поверх страницы (через components.html)."""
    if not image_bytes:
        return
    b64 = base64.b64encode(image_bytes).decode("ascii")
    safe_title = (title or "Фото").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    html = f"""
    <div id="pg-fs-overlay" style="
        position:fixed;inset:0;z-index:99999;background:rgba(0,0,0,0.92);
        display:flex;flex-direction:column;align-items:center;justify-content:center;
        padding:12px;box-sizing:border-box;
    ">
        <div style="color:#fff;font-size:14px;margin-bottom:8px;max-width:95vw;text-align:center;word-break:break-word;">{safe_title}</div>
        <img src="data:image/jpeg;base64,{b64}" style="max-width:98vw;max-height:92vh;object-fit:contain;border-radius:4px;" alt="{safe_title}" />
        <div style="margin-top:12px;display:flex;gap:8px;flex-wrap:wrap;justify-content:center;">
            <button id="pg-fs-close" type="button" style="
                padding:8px 20px;font-size:14px;cursor:pointer;
                background:#fff;color:#222;border:none;border-radius:6px;
            ">Закрыть</button>
        </div>
    </div>
    <script>
    (function() {{
        var overlay = document.getElementById('pg-fs-overlay');
        var btn = document.getElementById('pg-fs-close');
        function closeOverlay() {{
            if (overlay && overlay.parentNode) overlay.parentNode.removeChild(overlay);
        }}
        if (btn) btn.addEventListener('click', closeOverlay);
        if (overlay) overlay.addEventListener('click', function(e) {{
            if (e.target === overlay) closeOverlay();
        }});
        document.addEventListener('keydown', function onKey(e) {{
            if (e.key === 'Escape') {{ closeOverlay(); document.removeEventListener('keydown', onKey); }}
        }});
    }})();
    </script>
    """
    st.components.v1.html(html, height=720, scrolling=False)