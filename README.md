# NDVI Dashboard (Sentinel-2, Germany, 2017–2024)

A Streamlit dashboard that compares seasonal NDVI between two years using Sentinel-2 Surface Reflectance in Google Earth Engine. Select a city, set an ROI radius, pick a season and two years, swipe the side-by-side map to compare NDVI, then view NDVI statistics, histograms, and download outputs (CSV, PNG, GeoTIFF).

## Features
- City picker map (Germany) with nearest-city selection
- Seasonal NDVI composites (Spring, Summer, Autumn, Winter) from Sentinel-2 SR
- Side-by-side swipe comparison of NDVI layers
- Adjustable ROI radius (buffer around city)
- Basic NDVI statistics (min, quartiles, mean, std, max) for ROI samples
- Clean histogram charts for left and right selections
- Downloads:
  - Sampled NDVI values as CSV
  - Histogram as PNG
  - NDVI raster as GeoTIFF (ROI)

## Data and Method
- Dataset: `COPERNICUS/S2_SR_HARMONIZED` (Sentinel-2 Surface Reflectance)
- Cloud mask: QA60 bitmask (cloud and cirrus bits)
- Scaling: B2, B3, B4, B8 divided by 10000
- Composite: median of the seasonal collection
- NDVI formula: (NIR - Red) / (NIR + Red), using B8 (NIR) and B4 (Red)

### Seasons used
- Spring: Mar 1 to May 31
- Summer: Jun 1 to Aug 31
- Autumn: Sep 1 to Nov 30
- Winter: Jan 1 to Feb 28/29, plus Dec 1 to Dec 31

## Project Structure
```text
NDVI-Dashboard/
  requirements.txt
  .gitignore
  README.md
  src/
    app.py
  data/          (optional)


## Requirements

Python 3.9+ recommended

A Google Earth Engine account with access enabled

Main Python packages:

streamlit

streamlit-folium

folium

geemap

earthengine-api

pandas

numpy

matplotlib

## Setup (Windows PowerShell)
1) Create and activate a virtual environment

If you are working from an external USB, first cd into that drive (example: F:\).

## Powershell
cd F:\NDVI-Dashboard
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip

2) Install dependencies
## Powershell
pip install -r requirements.txt

3) Authenticate Google Earth Engine (first time only)
## Powershell 
python -c "import ee; ee.Authenticate()"
python -c "import ee; ee.Initialize(); print('EE initialized')"

4) Run the App
## Powershell
streamlit run src/app.py

utputs and Downloads

CSV: sampled NDVI values used for statistics and histograms

PNG: histogram image for left or right selection

GeoTIFF: NDVI raster clipped to the selected ROI (download is prepared on demand)

Notes and Limitations

QA60 masking is fast but may not remove thin clouds/haze in all cases.

Winter composites merge Jan–Feb and Dec of the same year as a seasonal approximation.

Sampling is random up to the chosen maximum, statistics/histograms are based on the sampled pixels.

GeoTIFF export can take time for large ROIs or small export scales (for example 10 m).

Important: Do not commit Earth Engine IDs or credentials

Do not hardcode any Earth Engine project ID in app.py.

Do not upload local credentials or tokens to GitHub.

The app uses ee.Initialize() and will work locally after you authenticate once.