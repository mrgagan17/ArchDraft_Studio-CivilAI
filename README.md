# ArchDraft Studio (CivilAI)

A full-stack Indian residential CAD & civil engineering design workbench built with **React + TypeScript + Tailwind CSS** and **Python + FastAPI + Shapely + ReportLab**.

Given a plot's **Total Sq. Ft.**, **BHK**, **Plot Road Facing**, **Architect / Studio Name**, and **Client Name**, the application guides users through a **4-Step Cascading CAD Workflow**—producing **5 distinct architectural options at each stage** that remain mathematically locked to the primary wall plan—and exports print-ready vector PDFs and 4K PNG drawing sets under the designer's own title block.

---

## Key Features:

### 1. Mathematical & Civil Engineering Accuracy
- **Exact Footprint & Wall Accounting:** Computes realistic residential plot ratios (`1:1.25`–`1:1.65`) within `±1%` of target Sq. Ft., or accepts custom `Width × Length` dimensions.
- **Standard Wall Thicknesses:** `9"` (`0.75 ft`) outer laterite walls, `6"` (`0.50 ft`) structural block dividers, `4"` (`0.333 ft`) brick partitions, and RCC columns at structural intersections.
- **Automated Geometry Verification:** Uses `Shapely` to assert zero overlapping room polygons, BFS graph validation to ensure every room connects via doors or archways, and exact inch-level summation of outer dimension chains.
- **Multi-Click Variation Engine:** Each click of **Generate New Designs** increments `variation_seed` to generate fresh plot proportions, wing orientations, and room layouts.

### 2. 4-Step Cascading CAD Workflow
1. **Wall Working Drawings (`5 Schemes`):**
   - *Classic Vastu Balanced*, *Open-Concept Modern*, *Privacy-First Wing*, *Central Courtyard Villa*, and *Grand Foyer & Luxury Suite*.
   - Color-coded walls, door swing arcs, opening marks (`MD`, `D`, `D1`, `d`, `O`, `W`, `W2`, `V`), rotated North Compass, and auto-calculated **Schedule of Openings**.
2. **Furniture Placement Layouts (`5 Schemes`):**
   - *Classic Family*, *Space-Saver / Minimalist*, *Entertainment & Hosting*, *Work-From-Home (WFH) Ready*, and *Senior-Friendly / Wide Clearance*.
   - Door-swing clearance checks prevent furniture from blocking door arcs.
3. **Electrical & Conduit Wiring Layouts (`5 Schemes`):**
   - *Budget / Essential*, *Standard Indian Residential*, *False Ceiling / Ambient Lighting*, *Heavy Appliance & Smart Home*, and *WFH & Tech-Optimized*.
   - Switchboards beside door latches (`@ HT 4'6"`), ceiling fans, lighting/power/AC/UPS circuits, Bezier wiring curves, and auto-counted **Electrical Code & Material Schedule**.
4. **Review & Exports:**
   - Room-by-room clear dimension & carpet area schedule.
   - **Complete Project PDF (`.pdf`):** 4-page Landscape A3 vector package (Summary + Wall + Furniture + Electrical).
   - **Complete Design Poster (`.png`):** High-resolution `3840×2160` 2×2 combined image.
   - **Individual CAD Sheets:** Export Wall, Furniture, or Electrical sheets as `.svg` or `.png`.

### 3. Authentication, Public Pages & Saved Design History
- **Public Pages:** Home (`/`), About Us (`/about`), Privacy Policy (`/privacy`), and Login / Sign Up (`/login`, `/signup`).
- **Protected Designing Studio (`/studio`):** Accessible only to signed-in users via SQLite (`PBKDF2-HMAC-SHA256` password hashing + Bearer session tokens).
- **Persistent Design History:** Automatically saves in-progress and completed designs per user so switching pages or refreshing never loses work.

---

## Tech Stack:

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Lucide Icons
- **Backend:** Python 3.11+, FastAPI, Uvicorn, Pydantic v2, Shapely, SQLite
- **Vector CAD & Export Engine:** Programmatic SVG generator, ReportLab, `svglib`, PyMuPDF (`fitz`), Pillow

---

## Project Structure:

```text
├── backend/
│   ├── app/
│   │   ├── auth.py               # SQLite auth, sessions & per-user design history
│   │   ├── electrical_solver.py  # 5 electrical & wiring layout generators
│   │   ├── export_service.py     # 4-page A3 vector PDF, 4K PNG poster & sheet exports
│   │   ├── floorplan_solver.py   # 5 distinct wall plan topologies + variation engine
│   │   ├── furniture_solver.py   # 5 door-safe furniture layout generators
│   │   ├── geometry_utils.py     # Feet-inches formatting, Shapely & BFS validators
│   │   ├── main.py               # FastAPI routes & production SPA serving
│   │   ├── models.py             # Pydantic schemas
│   │   ├── svg_common.py         # Shared CAD transform, compass, dimensions & title block
│   │   ├── svg_wall.py           # Wall working drawing SVG renderer
│   │   ├── svg_furniture.py      # Furniture layout SVG renderer
│   │   └── svg_electrical.py     # Electrical & Bezier wiring SVG renderer
│   ├── tests/
│   │   └── test_civilai.py       # Pytest geometry, auth, history & export suite
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/           # Navbar, CadViewport, OptionCards, ReviewExportView
│   │   ├── context/AuthContext.tsx
│   │   ├── pages/                # HomePage, AboutPage, PrivacyPage, AuthPage, StudioPage
│   │   ├── api.ts
│   │   ├── App.tsx
│   │   └── types.ts
│   ├── package.json
│   └── vercel.json
├── Dockerfile                    # Single-container production build (SPA + API)
└── render.yaml                   # Render Docker deployment blueprint
```

---

## Local Development:

### 1. Backend Setup
```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 2. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open **http://127.0.0.1:5173** in your browser.

### 3. Run Tests
```bash
pytest backend/tests/test_civilai.py -v
```

---

## Deployment (Vercel + Render):

1. **Deploy Backend on Render:**
   - Connect this repository on [Render](https://render.com) as a Blueprint/Docker Web Service (uses `render.yaml` & `Dockerfile`).
   - Copy the live backend URL (e.g., `https://archdraft-backend.onrender.com`).
2. **Deploy Frontend on Vercel:**
   - Import the repository on [Vercel](https://vercel.com) with **Root Directory** set to `frontend`.
   - Add environment variable `VITE_API_BASE` = your Render backend URL (no trailing slash).
   - Deploy (`frontend/vercel.json` handles SPA route rewrites).
