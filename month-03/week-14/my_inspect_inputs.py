from pathlib import Path

import geopandas as gpd
import pandas as pd
import pyogrio
import rasterio

CANDIDATES = [
    "mydata/wards_joined.gpkg",
    "mydata/ObioAkpor.gpkg",
    "mydata/Hospital_in_obioakpor.gpkg",
    "mydata/Health_in_obioakpor.gpkg",
    "mydata/Hospital_in_obioakpor.csv",
    "data/processed/my_ndvi.tif",
    "data/processed/my_coverage.gpkg",
    "data/processed/dem_reprojected.tif",
    "month-03/wards_table.csv",
]


def show_vector(path):
    for name, geom in pyogrio.list_layers(path):
        layer = gpd.read_file(path, layer=name)
        print(f"  layer {name!r}: {len(layer)} rows, {geom}, CRS {layer.crs}")
        print("   columns:", list(layer.columns))
        print("   bounds :", [round(v, 4) for v in layer.total_bounds])
        print(layer.drop(columns="geometry").head(3).to_string(max_colwidth=25))


def show_csv(path):
    table = pd.read_csv(path)
    print(f"  {len(table)} rows")
    print("   columns:", list(table.columns))
    print(table.head(3).to_string(max_colwidth=25))


def show_raster(path):
    with rasterio.open(path) as src:
        print(f"  CRS {src.crs}, {src.width}x{src.height}, bands {src.count}")
        print("   bounds:", [round(v, 2) for v in src.bounds])


for item in CANDIDATES:
    path = Path(item)
    print("\n==", item)
    if not path.exists():
        print("  (not found)")
    elif path.suffix == ".gpkg":
        show_vector(path)
    elif path.suffix == ".csv":
        show_csv(path)
    elif path.suffix == ".tif":
        show_raster(path)
