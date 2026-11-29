"""Inject verified official Tokyo restaurant JSON into the standalone offline
index.html guide (and optional ARTIFACT_HTML env target when building in devbox)."""

import json
import os
import re
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE_DIR, "scripts"))
from tokyo_geo_layers import TOKYO_GEO_LAYERS

DATA_PATH = os.path.join(BASE_DIR, "data", "tokyo_restaurants.json")
WORKSPACE_HTML = os.path.join(BASE_DIR, "index.html")
ARTIFACT_HTML = os.environ.get("ARTIFACT_HTML", "")

STANDALONE_THEME_CSS = """    :root, html.light {
      --background: #faf9f6;
      --foreground: #18181b;
      --card: #ffffff;
      --card-border: #eceae4;
      --border: #dedbd2;
      --muted-foreground: #57534e;
      --accent: #f3f1eb;
      --primary: #1c1917;
      --primary-foreground: #fafaf9;
      --placeholder: #a8a29e;
      color-scheme: light;
    }
    html.dark {
      --background: #111317;
      --foreground: #f4f4f5;
      --card: #1a1e25;
      --card-border: #272c35;
      --border: #333946;
      --muted-foreground: #a1a1aa;
      --accent: #252b36;
      --primary: #f4f4f5;
      --primary-foreground: #111317;
      --placeholder: #71717a;
      color-scheme: dark;
    }
    * { box-sizing: border-box; }
    body {
      background: var(--background);
      color: var(--foreground);
      font-family: -apple-system, BlinkMacSystemFont, "Apple SD Gothic Neo", "Pretendard", "Noto Sans KR", "Malgun Gothic", "Segoe UI", sans-serif;
      font-size: 14px;
      line-height: 1.5;
    }"""

STANDALONE_THEME_INIT = """  <script src="./assets/tailwindcss.min.js"></script>
  <script>
    if (window.tailwind) {
      window.tailwind.config = { darkMode: 'class' };
    }
    (function () {
      var key = 'space_tamnik_tokyo_theme_v1';
      var saved = null;
      try { saved = localStorage.getItem(key); } catch (_) {}
      var isDark = saved === 'dark' || (!saved && window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches);
      var root = document.documentElement;
      root.classList.remove('light', 'dark');
      root.classList.add(isDark ? 'dark' : 'light');
    })();
  </script>"""

STANDALONE_THEME_BTN = """        <button id="btn-theme" type="button" title="라이트/다크 테마 전환"
          class="text-xs px-2.5 py-1.5 rounded-lg bg-[var(--card)] border border-[var(--border)] text-[var(--foreground)] hover:bg-[var(--accent)] transition font-medium cursor-pointer">
          🌓 테마
        </button>"""

STANDALONE_THEME_BIND = """      // Standalone light/dark theme toggle
      (function () {
        const themeBtn = document.getElementById('btn-theme');
        if (!themeBtn) return;
        const THEME_KEY = 'space_tamnik_tokyo_theme_v1';
        function syncThemeBtn() {
          const isDark = document.documentElement.classList.contains('dark');
          themeBtn.textContent = isDark ? '☀️ 라이트' : '🌙 다크';
        }
        syncThemeBtn();
        themeBtn.addEventListener('click', () => {
          const root = document.documentElement;
          const nextDark = !root.classList.contains('dark');
          root.classList.remove('light', 'dark');
          root.classList.add(nextDark ? 'dark' : 'light');
          try { localStorage.setItem(THEME_KEY, nextDark ? 'dark' : 'light'); } catch (_) {}
          syncThemeBtn();
          window.dispatchEvent(new Event('themechange'));
        });
      })();

      window.addEventListener('themechange', () => {"""


def build_payload():
    with open(DATA_PATH, encoding="utf-8") as f:
        d = json.load(f)
    slim_venues = []
    for v in d["venues"]:
        gmap_short = (
            v["googleMapsUrl"].replace("https://maps.app.goo.gl/", "")
            if "maps.app.goo.gl/" in v["googleMapsUrl"]
            else ""
        )
        slim_venues.append({
            "id": v["id"],
            "n": v["storeName"],
            "a": v["address"][:80],
            "h": v["hours"][:65],
            "m": v["menu"][:80],
            "la": round(v["lat"], 5),
            "ln": round(v["lng"], 5),
            "g": v["genre"],
            "mc": 1 if v["isMatcha"] else 0,
            "z": v["zone"],
            "zl": v["zoneLabel"],
            "nh": v["nearestHub"],
            "nk": v["nearestKm"],
            "ds": [
                v["dists"]["sensoji"],
                v["dists"]["harajuku"],
                v["dists"]["shinjuku"],
                v["dists"]["nerima"],
            ],
            "rn": v["routeNote"],
            "vd": v["verdict"],
            "vl": v["verdictLabel"],
            "hf": 1 if v["isHof"] else 0,
            "rt": v["explicitRating"],
            "bg": v["bgmStatus"],
            "bl": v["bgmLabel"],
            "sc": v["sentimentScore"],
            "st": v["sentimentTier"],
            "vw": v["totalViews"],
            "lk": v["likes"],
            "dt": v["publishedAt"],
            "tp": v["tips"][:4],
            "sm": v["summary"][:175],
            "gm": gmap_short,
            "cm": [[c["likes"], c["author"][:20], c["text"][:125]] for c in v["topComments"][:3]],
            "sh": [[s["id"], s["title"][:50], s["verdict"], s["bgmStatus"], s["views"]] for s in v["shorts"]],
        })

    payload = json.dumps(
        {
            "hubs": d["hubs"],
            "roundups": [[r["id"], r["title"], r["views"]] for r in d["roundups"]],
            "stats": {
                "pl": d["totalPlaylistVideos"],
                "sh": d["totalSingleShorts"],
                "uv": d["uniqueVenues"],
            },
            "geo": TOKYO_GEO_LAYERS,
            "v": slim_venues,
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return payload.replace("</", "<\\/")


def inject_payload(html: str, payload: str) -> str:
    placeholder = "/*__TOKYO_DATA_JSON__*/"
    if placeholder in html:
        return html.replace(placeholder, payload, 1)
    return re.sub(
        r'(<script id="app-data" type="application/json">)(.*?)(</script>)',
        lambda m: m.group(1) + payload + m.group(3),
        html,
        count=1,
        flags=re.S,
    )


def make_standalone(html: str) -> str:
    """Convert host-themed HTML into a 100% offline standalone browser HTML file."""
    out = html
    # 1. Local bundled Tailwind + darkMode:'class' + initial theme class
    if "https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js" in out:
        out = out.replace(
            '  <script src="https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js"></script>',
            STANDALONE_THEME_INIT,
            1,
        )
    # 2. Inject standalone CSS custom properties for light & dark mode
    if "--background:" not in out:
        out = out.replace(
            """    * { box-sizing: border-box; }
    body {
      background: var(--background);
      color: var(--foreground);
      font-size: 14px;
      line-height: 1.5;
    }""",
            STANDALONE_THEME_CSS,
            1,
        )
    # 3. Add theme toggle button to header
    if 'id="btn-theme"' not in out:
        out = out.replace(
            '        <button id="btn-legend" type="button"',
            STANDALONE_THEME_BTN + '\n        <button id="btn-legend" type="button"',
            1,
        )
    # 4. Wire up theme toggle handler
    if "space_tamnik_tokyo_theme_v1" not in out.split("</style>", 1)[-1]:
        out = out.replace(
            "      window.addEventListener('themechange', () => {",
            STANDALONE_THEME_BIND,
            1,
        )
    return out


def main():
    payload = build_payload()

    if ARTIFACT_HTML and os.path.exists(ARTIFACT_HTML):
        with open(ARTIFACT_HTML, encoding="utf-8") as f:
            artifact_src = f.read()
        updated_artifact = inject_payload(artifact_src, payload)
        with open(ARTIFACT_HTML, "w", encoding="utf-8") as f:
            f.write(updated_artifact)
        standalone_html = make_standalone(updated_artifact)
        with open(WORKSPACE_HTML, "w", encoding="utf-8") as f:
            f.write(standalone_html)
        print(f"Injected {len(payload):,} chars JSON -> artifact & standalone {WORKSPACE_HTML}")
    else:
        with open(WORKSPACE_HTML, encoding="utf-8") as f:
            ws_src = f.read()
        updated_ws = make_standalone(inject_payload(ws_src, payload))
        with open(WORKSPACE_HTML, "w", encoding="utf-8") as f:
            f.write(updated_ws)
        print(f"Injected {len(payload):,} chars JSON -> standalone {WORKSPACE_HTML}")


if __name__ == "__main__":
    main()
