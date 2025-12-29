import math
import io
import os
import tempfile

import streamlit as st
from streamlit_folium import st_folium
import folium
from folium.plugins import SideBySideLayers
import ee
import geemap.foliumap as geemap
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

st.set_page_config(page_title="NDVI Dashboard (S2, Germany) 2017–2024", layout="wide")

with st.spinner("Initializing Google Earth Engine…"):
    try:
        ee.Initialize()
    except Exception:
        ee.Authenticate()
        ee.Initialize()

YEARS = list(range(2017, 2025))
SEASONS = ["Spring", "Summer", "Autumn", "Winter"]
VIS_NDVI = {
    "min": 0.0,
    "max": 1.0,
    "palette": ["brown", "beige", "yellow", "lightgreen", "green", "darkgreen"],
}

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
    return img.addBands(img.select(["B2", "B3", "B4", "B8"]).divide(10000), overwrite=True)

def s2_ndvi_composite(year: int, season: str, roi: ee.Geometry) -> ee.Image:
    col = ee.ImageCollection([])
    for start, end in season_date_ranges(year, season):
        sub = (
            ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
            .filterBounds(roi)
            .filterDate(start, end)
            .map(mask_s2_clouds)
            .map(scale_s2)
            .select(["B4", "B8", "QA60"])
        )
        col = col.merge(sub)
    comp = col.median()
    return comp.normalizedDifference(["B8", "B4"]).rename("NDVI")

def haversine_m(lat1, lon1, lat2, lon2):
    R = 6371000.0
    p = math.pi / 180.0
    dlat = (lat2 - lat1) * p
    dlon = (lon2 - lon1) * p
    a = (math.sin(dlat / 2) ** 2 +
         math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin(dlon / 2) ** 2)
    return 2 * R * math.asin(math.sqrt(a))

def nearest_city(lat, lon):
    best_name, best_dist = None, 1e12
    for name, cfg in CITIES.items():
        d = haversine_m(lat, lon, cfg["lat"], cfg["lon"])
        if d < best_dist:
            best_name, best_dist = name, d
    return best_name, best_dist

def basic_stats(series: pd.Series) -> dict:
    s = series.dropna()
    if s.empty:
        return {"count": 0}
    return {
        "count": int(s.shape[0]),
        "min": float(s.min()),
        "p25": float(s.quantile(0.25)),
        "median": float(s.median()),
        "mean": float(s.mean()),
        "p75": float(s.quantile(0.75)),
        "max": float(s.max()),
        "std": float(s.std(ddof=1)) if s.shape[0] > 1 else 0.0,
    }

@st.cache_data(show_spinner=False)
def ee_sample_ndvi_to_df(
    _img,          # do not hash EE objects
    _roi,          # do not hash EE objects
    scale_m: int,
    max_samples: int,
    seed: int = 7,
    cache_key: str = "",
) -> pd.DataFrame:
    _ = cache_key  # make caching depend on a hashable key
    fc = _img.sample(
        region=_roi,
        scale=scale_m,
        numPixels=max_samples,
        seed=seed,
        geometries=False
    )
    info = fc.getInfo()
    vals = []
    for f in info.get("features", []):
        props = f.get("properties", {})
        v = props.get("NDVI", None)
        if v is not None:
            vals.append(v)
    return pd.DataFrame({"NDVI": vals})

def make_hist_figure(values: np.ndarray, bins: int, title: str):
    values = values[np.isfinite(values)]
    values = np.clip(values, 0.0, 1.0)

    counts, edges = np.histogram(values, bins=bins, range=(0.0, 1.0))
    centers = (edges[:-1] + edges[1:]) / 2.0
    width = (edges[1] - edges[0]) * 0.95

    fig = plt.figure(figsize=(7.5, 3.6), dpi=160)
    ax = fig.add_subplot(111)
    ax.bar(centers, counts, width=width)
    ax.set_title(title)
    ax.set_xlabel("NDVI")
    ax.set_ylabel("Count")
    ax.set_xlim(0.0, 1.0)
    ax.set_xticks(np.linspace(0, 1, 6))
    ax.grid(True, axis="y", alpha=0.25)
    fig.tight_layout()
    return fig

def fig_to_png_bytes(fig) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight")
    plt.close(fig)
    return buf.getvalue()

@st.cache_data(show_spinner=False)
def export_ndvi_geotiff_bytes(
    _img,          # EE Image, unhashable
    _roi,          # EE Geometry, unhashable
    scale_m: int,
    cache_key: str,
) -> bytes:
    _ = cache_key
    tmp_dir = tempfile.mkdtemp()
    out_path = os.path.join(tmp_dir, f"{cache_key}.tif")

    # Downloads a GeoTIFF locally (your Streamlit runs on your machine)
    geemap.ee_export_image(
        _img,
        filename=out_path,
        scale=scale_m,
        region=_roi,
        file_per_band=False,
        verbose=False,
        timeout=300,
    )

    with open(out_path, "rb") as f:
        data = f.read()

    return data

st.title("🌿 NDVI Dashboard — Sentinel-2 (Germany, 2017–2024)")
st.caption("Click a city on the small map below to select it, choose a season and two years, then swipe to compare NDVI.")

with st.sidebar:
    season = st.selectbox("Season", SEASONS, index=1)
    left_year = st.selectbox("Left year", YEARS, index=0)
    right_year = st.selectbox("Right year", YEARS, index=len(YEARS) - 1)
    radius_m = st.slider("Radius around city (m)", 5000, 40000, 15000, 1000)
    fallback_city = st.selectbox("…or pick a city here", list(CITIES.keys()))

    st.divider()
    st.subheader("Statistics")
    sample_scale_m = st.selectbox("Sampling scale (m)", [10, 20, 30, 60, 100], index=2)
    max_samples = st.slider("Max sampled pixels", 500, 20000, 5000, 500)
    hist_bins = st.slider("Histogram bins", 10, 80, 30, 5)

    st.divider()
    st.subheader("Downloads")
    export_scale_m = st.selectbox("GeoTIFF export scale (m)", [10, 20, 30, 60, 100], index=2)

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
    ndvi_L = s2_ndvi_composite(left_year, season, roi).clip(roi)
    ndvi_R = s2_ndvi_composite(right_year, season, roi).clip(roi)

st.subheader("2) Swipe to compare NDVI")
m = folium.Map(location=[city_lat, city_lon], zoom_start=11, control_scale=True, tiles="CartoDB positron")

left_layer = geemap.ee_tile_layer(ndvi_L, VIS_NDVI, f"{season} {left_year}")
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

st.subheader("3) NDVI statistics and histogram (ROI)")
colA, colB = st.columns(2, gap="large")

with st.spinner("Sampling NDVI pixels for stats…"):
    key_L = f"{selected_city}_{season}_{left_year}_{radius_m}_{sample_scale_m}_{max_samples}_{hist_bins}"
    key_R = f"{selected_city}_{season}_{right_year}_{radius_m}_{sample_scale_m}_{max_samples}_{hist_bins}"

    df_L = ee_sample_ndvi_to_df(
        ndvi_L, roi, scale_m=sample_scale_m, max_samples=max_samples, seed=11, cache_key=key_L
    )
    df_R = ee_sample_ndvi_to_df(
        ndvi_R, roi, scale_m=sample_scale_m, max_samples=max_samples, seed=22, cache_key=key_R
    )

stats_L = basic_stats(df_L["NDVI"]) if "NDVI" in df_L else {"count": 0}
stats_R = basic_stats(df_R["NDVI"]) if "NDVI" in df_R else {"count": 0}

with colA:
    st.markdown(f"**Left ({season} {left_year})**")
    if stats_L.get("count", 0) == 0:
        st.warning("No sampled NDVI values. Try increasing radius or max samples.")
        hist_png_L = None
    else:
        st.dataframe(pd.DataFrame([stats_L]), use_container_width=True, hide_index=True)
        figL = make_hist_figure(df_L["NDVI"].to_numpy(), bins=hist_bins, title=f"NDVI Histogram ({season} {left_year})")
        st.pyplot(figL, use_container_width=True)
        hist_png_L = fig_to_png_bytes(figL)

with colB:
    st.markdown(f"**Right ({season} {right_year})**")
    if stats_R.get("count", 0) == 0:
        st.warning("No sampled NDVI values. Try increasing radius or max samples.")
        hist_png_R = None
    else:
        st.dataframe(pd.DataFrame([stats_R]), use_container_width=True, hide_index=True)
        figR = make_hist_figure(df_R["NDVI"].to_numpy(), bins=hist_bins, title=f"NDVI Histogram ({season} {right_year})")
        st.pyplot(figR, use_container_width=True)
        hist_png_R = fig_to_png_bytes(figR)

st.subheader("4) Downloads")
d1, d2 = st.columns(2, gap="large")

with d1:
    if not df_L.empty:
        st.download_button(
            label=f"Download sampled NDVI CSV (Left: {season} {left_year})",
            data=df_L.to_csv(index=False).encode("utf-8"),
            file_name=f"ndvi_samples_{selected_city}_{season}_{left_year}.csv".replace(" ", "_"),
            mime="text/csv",
            use_container_width=True,
        )
    if hist_png_L:
        st.download_button(
            label=f"Download histogram PNG (Left: {season} {left_year})",
            data=hist_png_L,
            file_name=f"ndvi_hist_{selected_city}_{season}_{left_year}.png".replace(" ", "_"),
            mime="image/png",
            use_container_width=True,
        )

with d2:
    if not df_R.empty:
        st.download_button(
            label=f"Download sampled NDVI CSV (Right: {season} {right_year})",
            data=df_R.to_csv(index=False).encode("utf-8"),
            file_name=f"ndvi_samples_{selected_city}_{season}_{right_year}.csv".replace(" ", "_"),
            mime="text/csv",
            use_container_width=True,
        )
    if hist_png_R:
        st.download_button(
            label=f"Download histogram PNG (Right: {season} {right_year})",
            data=hist_png_R,
            file_name=f"ndvi_hist_{selected_city}_{season}_{right_year}.png".replace(" ", "_"),
            mime="image/png",
            use_container_width=True,
        )

st.subheader("5) Download NDVI GeoTIFF (ROI)")
g1, g2 = st.columns(2, gap="large")

with g1:
    if st.button(f"Prepare GeoTIFF (Left: {season} {left_year})", use_container_width=True):
        with st.spinner("Exporting GeoTIFF from Earth Engine…"):
            key = f"ndvi_{selected_city}_{season}_{left_year}_{radius_m}_{export_scale_m}".replace(" ", "_")
            tif_bytes = export_ndvi_geotiff_bytes(ndvi_L, roi, scale_m=export_scale_m, cache_key=key)
        st.download_button(
            label="Download GeoTIFF (Left)",
            data=tif_bytes,
            file_name=f"{key}.tif",
            mime="image/tiff",
            use_container_width=True,
        )

with g2:
    if st.button(f"Prepare GeoTIFF (Right: {season} {right_year})", use_container_width=True):
        with st.spinner("Exporting GeoTIFF from Earth Engine…"):
            key = f"ndvi_{selected_city}_{season}_{right_year}_{radius_m}_{export_scale_m}".replace(" ", "_")
            tif_bytes = export_ndvi_geotiff_bytes(ndvi_R, roi, scale_m=export_scale_m, cache_key=key)
        st.download_button(
            label="Download GeoTIFF (Right)",
            data=tif_bytes,
            file_name=f"{key}.tif",
            mime="image/tiff",
            use_container_width=True,
        )
