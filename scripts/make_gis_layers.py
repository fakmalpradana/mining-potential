"""Build Hyatma's GIS hand-over files (tasks #4 and #5) from the files in data/raw.

Outputs in data/processed (names and formats from the data contract):
    grid_250m.tif         250 m template: 1 = Northern Ireland land, 0 = outside
    gravity_bouguer.tif   EIGEN-6C4 simple Bouguer anomaly (mGal), resampled to the template
    dist_to_fault.tif     distance to the nearest mapped fault (m), resampled to the template
    deposit_holdout.gpkg  10 km buffers around the Curraghinalt and Cavanacaw gold deposits

The template copies the grid that Gavin already used for features_grid250.parquet
(origin x 188500, y 453250, 712 x 574 cells), so every cell_id stays the same.

Usage (from the repo folder):
    python scripts/make_gis_layers.py
"""

from pathlib import Path  # handles file paths

import geopandas as gpd  # vector layers
import numpy as np  # arrays
import rasterio  # GeoTIFF reading and writing
from rasterio.features import rasterize  # turns polygons into raster cells
from rasterio.transform import from_origin  # builds the pixel grid
from rasterio.warp import Resampling, reproject  # resamples rasters onto another grid
from shapely.geometry import Point  # point shapes

ROOT = Path(__file__).resolve().parents[1]  # repo folder
RAW = ROOT / "data" / "raw"  # raw downloads
OUT = ROOT / "data" / "processed"  # hand-over folder

CRS = "EPSG:29902"  # team CRS: Irish Grid (TM65), metres
CELL = 250  # cell size in metres
X0, Y0 = 188_500, 453_250  # top-left corner of Gavin's grid
WIDTH, HEIGHT = 712, 574  # number of columns and rows
TRANSFORM = from_origin(X0, Y0, CELL, CELL)  # pixel grid: corner + cell size
NODATA = -9999.0  # contract nodata value for float rasters

BOUNDARY = RAW / "01_NorthernIrelandData" / "02_NorthernIrelandBDY" / "Dissolved" / "NI_AR_Boundary.shp"  # NI outline
GRAVITY = RAW / "02_GravityAnomaly" / "EIGEN-6C4" / "eigen6c4_scb_2109_tm65.tif"  # Hyatma's gravity in TM65
FAULT_DIST = RAW / "01_NorthernIrelandData" / "01_GeologyMap250K" / "FaultLine_Distance.tif"  # Hyatma's fault distance

# Deposit centres from GSNI_mineral_occurrences_updated-v2.csv ("[Major Deposit]" rows), Irish Grid metres
DEPOSITS = {
    "Curraghinalt": (257_700, 386_000),  # Curraghinalt Gold Deposit, c. 5 km E of Gortin
    "Cavanacaw": (240_100, 370_800),  # Cavanacaw (Omagh Gold Mine), W of Omagh
}
RADIUS_M = 10_000.0  # buffer radius: at least one spatial block (10 km), as agreed in the plan

PROFILE = {  # GeoTIFF settings shared by every output raster
    "driver": "GTiff", "width": WIDTH, "height": HEIGHT, "count": 1,  # size and one band
    "crs": CRS, "transform": TRANSFORM, "compress": "deflate",  # location and compression
}


def make_template():
    """grid_250m.tif: 1 for cells whose centre is on Northern Ireland land, 0 elsewhere."""
    land = gpd.read_file(BOUNDARY).to_crs(CRS)  # Northern Ireland outline
    mask = rasterize(land.geometry, out_shape=(HEIGHT, WIDTH), transform=TRANSFORM, fill=0,  # 0 outside
                     default_value=1, dtype="uint8")  # 1 inside
    with rasterio.open(OUT / "grid_250m.tif", "w", dtype="uint8", **PROFILE) as dst:  # create the file
        dst.write(mask, 1)  # write the land mask
    print(f"grid_250m.tif: {WIDTH} x {HEIGHT} cells, {int(mask.sum())} on land")  # summary


def resample_to_template(src_path, out_name):
    """Resample one raster onto the template grid (bilinear) and save it as float32 with nodata -9999."""
    out = np.full((HEIGHT, WIDTH), NODATA, dtype="float32")  # start with "no data" everywhere
    with rasterio.open(src_path) as src:  # open the source raster
        reproject(
            source=rasterio.band(src, 1),  # band 1 of the source
            destination=out,  # our empty template array
            dst_transform=TRANSFORM, dst_crs=CRS,  # target grid
            src_nodata=src.nodata, dst_nodata=NODATA,  # keep nodata as nodata
            resampling=Resampling.bilinear,  # smooth interpolation between source cells
        )
    with rasterio.open(OUT / out_name, "w", dtype="float32", nodata=NODATA, **PROFILE) as dst:  # create the file
        dst.write(out, 1)  # write the values
    valid = out[out != NODATA]  # cells that got a value
    print(f"{out_name}: {valid.size} cells with data, range {valid.min():.1f} to {valid.max():.1f}")  # summary


def make_deposit_polygon():
    """deposit_holdout.gpkg: one 10 km circle around each known gold deposit."""
    deposits = gpd.GeoDataFrame(
        {"name": list(DEPOSITS), "radius_m": [RADIUS_M] * len(DEPOSITS)},  # contract columns
        geometry=[Point(xy).buffer(RADIUS_M) for xy in DEPOSITS.values()],  # circles around the centres
        crs=CRS,  # team CRS
    )
    deposits.to_file(OUT / "deposit_holdout.gpkg", layer="deposit_holdout", driver="GPKG")  # layer name = file name
    print(f"deposit_holdout.gpkg: {', '.join(DEPOSITS)} with {RADIUS_M / 1000:.0f} km radius")  # summary


if __name__ == "__main__":  # run only when called as a script
    OUT.mkdir(parents=True, exist_ok=True)  # make sure the output folder exists
    make_template()  # 1. grid template
    resample_to_template(GRAVITY, "gravity_bouguer.tif")  # 2. gravity
    resample_to_template(FAULT_DIST, "dist_to_fault.tif")  # 3. distance to faults
    make_deposit_polygon()  # 4. deposit polygon
