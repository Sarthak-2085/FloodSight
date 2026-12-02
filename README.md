# FloodSight

### Exploring Relative Flood Susceptibility Across Mumbai Metropolitan Region

FloodSight is a free, offline-capable academic atlas that visualizes relative flood susceptibility across the Mumbai Metropolitan Region (MMR), Maharashtra. It combines geospatial analysis, terrain indicators, environmental datasets, and an interactive React dashboard to explore flood-prone areas.

**Live Demo:** [https://floodsight-blue.vercel.app/](https://floodsight-blue.vercel.app/)

## Key Features

- **Interactive Flood Map:** Explore susceptibility zones with pan, zoom, selection, and multiple map layers.
- **Environmental Layers:** Visualize elevation, slope, water proximity, rainfall, built-up share, and population density.
- **Zone Analysis:** Rank regions by susceptibility score and filter by classification.
- **Satellite Comparison:** Explore Sentinel-2 optical and Sentinel-1 radar observations over Thane Creek.
- **Historical Flood Archive:** Access documented events, including the 2005 Mumbai floods and 2019 Badlapur–Vangani rail flooding.
- **Data Transparency:** Review data sources, processing methods, assumptions, and limitations.
- **Offline Support:** Run the complete application locally without external map services or API keys.

## Technology Stack

| Component     | Technologies                         |
| ------------- | ------------------------------------ |
| Frontend      | React, TypeScript, Tailwind CSS      |
| Mapping       | Leaflet                              |
| Backend       | Python, FastAPI                      |
| Geospatial    | GeoPandas, Shapely, Rasterio, PyProj |
| Data Analysis | NumPy, Pandas, Scikit-learn          |
| Database      | SQLite                               |
| Visualization | Recharts                             |

## Susceptibility Methodology

FloodSight calculates an experimental relative susceptibility score using three terrain factors:

- Elevation – 40%
- Slope – 25%
- Proximity to water – 35%

Each factor is normalized and combined into a score from 0–100, classified into five categories:

Very Low, Low, Moderate, High, and Very High.

The MMR study uses a 4 km grid comprising **426 zones covering approximately 5,354 km²**.

## Data Sources

The project integrates publicly available datasets:

- WRI – MMR research boundary
- Mapzen Terrain Tiles – Elevation and slope
- OpenStreetMap / OpenFreeMap – Water features
- CHIRPS – Rainfall data
- European Commission JRC GHSL – Population and built-up data
- Copernicus Sentinel-1 and Sentinel-2 – Satellite observations
- IMD and Government of India PIB – Historical flood reports

## Run Locally (Windows)

**Requirements:** Python 3.12 (64-bit), Node.js 22 or 24, and npm.

1. Clone the repository:

```bash
git clone https://github.com/Sarthak-2085/FloodSight.git
cd FloodSight
```

2. Install backend dependencies:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

3. Install frontend dependencies and build:

```powershell
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
```

4. Start the application:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

5. Open [**http://127.0.0.1:8000**](http://127.0.0.1:8000)

API documentation: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

Internet is required for initial dependency installation. The bundled application runs locally without external map services.

## Project Structure

```text
FloodSight/
├── backend/
│   ├── data/
│   ├── geospatial/
│   ├── ml/
│   ├── tests/
│   └── main.py
├── frontend/
│   ├── src/
│   ├── public/
│   └── tests/
├── dist/
└── README.md
```

## Important Limitations

FloodSight is an academic screening and visualization tool, not a flood forecasting or early-warning system.

- Susceptibility scores are experimental and have not been locally accuracy-validated.
- The 4 km grid does not represent street-level or building-level flood risk.
- Scores are relative indices, not flood probabilities, inundation depths, or return periods.
- Satellite observations are not validated flood-inundation maps.
- The project does not include a scientifically trained machine learning model by default.

## Future Scope

- Validate susceptibility scores against independently observed flood events.
- Incorporate event-specific satellite-based flood extent mapping.
- Improve spatial resolution and drainage representation.
- Evaluate machine learning models using geographically independent training data.

---

*Built as an academic geospatial project exploring the intersection of AI, environmental data, and urban flood susceptibility.*
