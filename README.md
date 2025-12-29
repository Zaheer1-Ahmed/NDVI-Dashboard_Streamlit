# NDVI Dashboard (Sentinel-2, Germany, 2017–2024)

A Streamlit web dashboard that compares seasonal NDVI between two years using Sentinel-2 Surface Reflectance in Google Earth Engine. Select a city (click on the picker map or choose from the sidebar), set a radius, pick a season and two years, then swipe a side-by-side map slider to compare NDVI.

## Features
- City picker map (Germany) with nearest-city selection
- Seasonal NDVI composites (Spring, Summer, Autumn, Winter)
- Year-to-year comparison with a swipe slider (SideBySideLayers)
- Adjustable ROI radius (buffer around city)
- Cloud masking using Sentinel-2 QA60 bits
- NDVI computed from Sentinel-2 SR bands (B8 NIR, B4 Red)

## Data and Method
- Dataset: `COPERNICUS/S2_SR_HARMONONIZED` (Sentinel-2 Surface Reflectance)
- Cloud mask: QA60 bitmask (cloud and cirrus bits)
- Scaling: B2, B3, B4, B8 divided by 10000
- Composite: median of seasonal collection
- NDVI formula: (NIR - Red) / (NIR + Red)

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
