import math
import streamlit as st
from streamlit_folium import st_folium
import folium
from folium.plugins import SideBySideLayers
import ee
import geemap.foliumap as geemap

st.set_page_config(page_title="NDVI Dashboard (S2, Germany) 2017–2024", layout="wide")
PROJECT_ID = "ee-000"

with st.spinner("Initializing Google Earth Engine…"):
    try:
        ee.Initialize()
    except Exception:
        ee.Authenticate()
        ee.Initialize()

YEARS = list(range(2017, 2025))
SEASONS = ["Spring", "Summer", "Autumn", "Winter"]
VIS_NDVI = {"min": 0.0, "max": 1.0,
            "palette": ["brown", "beige", "yellow", "lightgreen", "green", "darkgreen"]}

CITIES = {
    "Berlin":    {"lat": 52.5200, "lon": 13.4050, "radius_m": 15000},
    "Hamburg":   {"lat": 53.5511, "lon":  9.9937, "radius_m": 15000},
    "Munich":    {"lat": 48.1351, "lon": 11.5820, "radius_m": 15000},
    "Cologne":   {"lat": 50.9375, "lon":  6.9603, "radius_m": 15000},
    "Frankfurt": {"lat": 50.1109, "lon":  8.6821, "radius_m": 15000},
    "Stuttgart": {"lat": 48.7758, "lon":  9.1829, "radius_m": 15000},
    "Leipzig":   {"lat": 51.3397, "lon": 12.3731, "radius_m": 15000},
    "Dresden":   {"lat": 51.0504, "lon": 13.7373, "radius_m": 15000},
    "Dortmund":  {"lat": 51.5136, "lon":  7.4653, "radius_m": 15000},
    "Bremen":    {"lat": 53.0793, "lon":  8.8017, "radius_m": 15000},
}

def _is_leap(y: int) -> bool:
    return (y % 4 == 0) and (y % 100 != 0 or y % 400 == 0)

def season_date_ranges(year: int, season: str):
    if season == "Spring":
        return [(f"{year}-03-01", f"{year}-05-31")]
    if season == "Summer":
        return [(f"{year}-06-01", f"{year}-08-31")]
    if season == "Autumn":
        return [(f"{year}-09-01", f"{year}-11-30")]
    feb_end = "29" if _is_leap(year) else "28"
    return [(f"{year}-01-01", f"{year}-02-{feb_end}"), (f"{year}-12-01", f"{year}-12-31")]

def mask_s2_clouds(img: ee.Image) -> ee.Image:
    qa = img.select("QA60")
    cloud = qa.bitwiseAnd(1 << 10).eq(0)
    cirrus = qa.bitwiseAnd(1 << 11).eq(0)
    return img.updateMask(cloud.And(cirrus))

def scale_s2(img: ee.Image) -> ee.Image:
    return img.addBands(img.select(["B2","B3","B4","B8"]).divide(10000), overwrite=True)

def s2_ndvi_composite(year: int, season: str, roi: ee.Geometry) -> ee.Image:
    col = ee.ImageCollection([])
    for start, end in season_date_ranges(year, season):
        sub = (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
               .filterBounds(roi).filterDate(start, end)
               .map(mask_s2_clouds).map(scale_s2)
               .select(["B4","B8","QA60"]))
        col = col.merge(sub)
    comp = col.median()
    return comp.normalizedDifference(["B8","B4"]).rename("NDVI")

def haversine_m(lat1, lon1, lat2, lon2):
    R = 6371000.0
    p = math.pi / 180.0
    dlat = (lat2 - lat1) * p
    dlon = (lon2 - lon1) * p
    a = (math.sin(dlat/2)**2 +
         math.cos(lat1*p) * math.cos(lat2*p) * math.sin(dlon/2)**2)
    return 2 * R * math.asin(math.sqrt(a))

def nearest_city(lat, lon):
    best_name, best_dist = None, 1e12
    for name, cfg in CITIES.items():
        d = haversine_m(lat, lon, cfg["lat"], cfg["lon"])
        if d < best_dist:
            best_name, best_dist = name, d
    return best_name, best_dist

st.title("🌿 NDVI Dashboard — Sentinel-2 (Germany, 2017–2024)")
st.caption("Click a city on the small map below to select it, choose a season and two years, then swipe to compare NDVI.")

with st.sidebar:
    season = st.selectbox("Season", SEASONS, index=1)
    left_year = st.selectbox("Left year", YEARS, index=0)
    right_year = st.selectbox("Right year", YEARS, index=len(YEARS)-1)
    radius_m = st.slider("Radius around city (m)", 5000, 40000, 15000, 1000)
    fallback_city = st.selectbox("…or pick a city here", list(CITIES.keys()))

st.subheader("1) Click a city to select")
picker = folium.Map(location=[51.163, 10.447], zoom_start=6, control_scale=True, tiles="OpenStreetMap")
for name, cfg in CITIES.items():
    folium.Marker([cfg["lat"], cfg["lon"]], popup=name, tooltip=name).add_to(picker)

pick_event = st_folium(picker, height=380, use_container_width=True)

selected_city = st.session_state.get("selected_city", None)
if pick_event and pick_event.get("last_clicked"):
    clk = pick_event["last_clicked"]
    sel_name, dist = nearest_city(clk["lat"], clk["lng"])
    if dist <= 40000:
        selected_city = sel_name
        st.session_state["selected_city"] = sel_name

if not selected_city:
    selected_city = fallback_city

st.info(f"Selected city: **{selected_city}**   |   Season: **{season}**   |   Left: **{left_year}** vs Right: **{right_year}**")

cfg = CITIES[selected_city]
city_lat, city_lon = cfg["lat"], cfg["lon"]
roi = ee.Geometry.Point([city_lon, city_lat]).buffer(radius_m)

with st.spinner("Building NDVI composites…"):
    ndvi_L = s2_ndvi_composite(left_year,  season, roi).clip(roi)
    ndvi_R = s2_ndvi_composite(right_year, season, roi).clip(roi)

st.subheader("2) Swipe to compare NDVI")
m = folium.Map(location=[city_lat, city_lon], zoom_start=11, control_scale=True, tiles="CartoDB positron")

left_layer  = geemap.ee_tile_layer(ndvi_L, VIS_NDVI, f"{season} {left_year}")
right_layer = geemap.ee_tile_layer(ndvi_R, VIS_NDVI, f"{season} {right_year}")

left_layer.add_to(m)
right_layer.add_to(m)
SideBySideLayers(left_layer, right_layer).add_to(m)

roi_outline = ee.Image().paint(roi, 0, 2)
geemap.ee_tile_layer(roi_outline, {"palette": ["black"]}, "ROI").add_to(m)
folium.Circle(location=[city_lat, city_lon], radius=radius_m, color="black", fill=False, weight=2).add_to(m)
folium.Marker([city_lat, city_lon], popup=selected_city, tooltip=selected_city).add_to(m)

st_folium(m, height=650, use_container_width=True)
st.caption("NDVI = (NIR - Red) / (NIR + Red) from Sentinel-2 SR (B8, B4), cloud-masked with QA60.")