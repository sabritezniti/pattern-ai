# Android Conversion Path (no rewrite)

The app is already structured for mobile:

1. **Backend stays FastAPI** (server or local via Termux / embedded later).
2. **Frontend is pure HTML/CSS/JS + SVG + Three.js** — runs inside Android WebView.
3. **Recommended packaging**: Capacitor or TWA (Trusted Web Activity).
4. **Geometry engine** returns JSON + SVG only — no desktop GUI libs.
5. **Auth / uploads / 3D viewer** already work on phone browsers.

## Quick Capacitor path (later)
- `npm create @capacitor/app`
- Point webDir to `static/`
- Add plugins: Camera, Filesystem, Share
- API base URL → your server or localhost tunnel

## Do NOT introduce
- Electron
- Desktop-only canvas toolkits
- Heavy React Native rewrite at this stage

Stay on web UI + solid API until Phase 6–7, then wrap.
