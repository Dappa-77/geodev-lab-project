import logging
import time
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import my_lga_tools as wt


WARDS = Path("mydata/ObioAkpor.gpkg")
WARDS_LAYER = None                      # None = the file's only layer
FACILITIES = Path("mydata/Hospital_in_obioakpor.gpkg")
FACILITIES_LAYER = None
REGISTER_CSV = Path("mydata/Hospital_in_obioakpor.csv")
RASTERS = {                             # output column: (file, decimals)
    "mean_ndvi": (Path("data/processed/my_ndvi.tif"), 3),
}
POPULATION_CSV = None                   # e.g. Path("data/raw/obio_population.csv")

# Column names as they appear in YOUR files
WARD_NAME_COL = "wardname"              # in the wards layer
REGISTER_WARD_COL = "ward"              # in the facility register, e.g. "Obio/Akpor 14"
REGISTER_OWNER_COL = "ownership"        # in the facility register
POP_NAME_COL = "ward"                   # in the population CSV (if used)
POP_VALUE_COL = "population"            # in the population CSV (if used)

WORKING_CRS = "EPSG:32632"              # UTM zone for Obio-Akpor
REACH_M = 2000
OUT_DIR = Path("month-03/week-14/outputs")
# ---------------------------------------------------------------------------

OUT_DIR.mkdir(parents=True, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)s  %(message)s",
    handlers=[
        logging.FileHandler(OUT_DIR / "pipeline.log", mode="w"),
        logging.StreamHandler(),
    ],
)
logging.getLogger("pyogrio").setLevel(logging.WARNING)
log = logging.getLogger("pipeline")


def need_columns(table, columns, name):
    """Stop early, with a clear message, if an expected column is missing."""
    missing = [c for c in columns if c not in table.columns]
    if missing:
        raise ValueError(f"{name} is missing {missing}; it has {list(table.columns)}")


def load():
    """Read every input and report how many rows each one has."""
    wards = wt.load_layer(WARDS, WARDS_LAYER)
    facilities = wt.load_layer(FACILITIES, FACILITIES_LAYER)
    register = pd.read_csv(REGISTER_CSV)
    population = pd.read_csv(POPULATION_CSV) if POPULATION_CSV else None
    log.info("Loaded %d wards, %d facilities, %d register rows",
             len(wards), len(facilities), len(register))
    return wards, facilities, register, population


def tidy(wards, register, population):
    """Rename messy columns to standard names so later steps never change."""
    need_columns(wards, [WARD_NAME_COL], "Wards layer")
    need_columns(register, [REGISTER_WARD_COL, REGISTER_OWNER_COL], "Register")
    wards = wards.rename(columns={WARD_NAME_COL: "ward_name"})
    register = register.rename(columns={REGISTER_WARD_COL: "ward",
                                        REGISTER_OWNER_COL: "ownership"})
    if population is not None:
        need_columns(population, [POP_NAME_COL, POP_VALUE_COL], "Population table")
        population = population.rename(columns={POP_NAME_COL: "ward",
                                                POP_VALUE_COL: "population"})
        population["population"] = pd.to_numeric(
            population["population"].astype(str).str.replace(",", "", regex=False),
            errors="coerce")
    return wards, register, population


def prepare(wards, facilities):
    """Put both vector layers in the working CRS with valid geometry."""
    wards = wt.prepare(wards, WORKING_CRS)
    facilities = wt.prepare(facilities, WORKING_CRS)
    log.info("Reprojected everything to %s", WORKING_CRS)
    return wards, facilities


def join_register(wards, register):
    """Summarise the facility register per ward and join it by ward number."""
    register = register.copy()
    register["join_key"] = register["ward"].apply(wt.ward_number)
    register["is_public"] = (
        register["ownership"].astype(str).str.strip().str.lower().eq("public"))
    summary = register.groupby("join_key").agg(
        register_total=("join_key", "size"),
        public_facilities=("is_public", "sum"),
    ).reset_index()
    wards["join_key"] = wards["ward_name"].apply(wt.ward_number)
    wards = wards.merge(summary, on="join_key", how="left")
    matched = wards["register_total"].notna().sum()
    if matched < len(wards):
        log.warning("Facility register matched only %d of %d wards",
                    matched, len(wards))
    wards[["register_total", "public_facilities"]] = (
        wards[["register_total", "public_facilities"]].fillna(0).astype(int))
    return wards


def join_population(wards, population):
    """Join population by ward number and estimate people beyond reach."""
    population = population.copy()
    population["join_key"] = population["ward"].apply(wt.ward_number)
    wards = wards.merge(
        population[["join_key", "population"]], on="join_key", how="left")
    matched = wards["population"].notna().sum()
    if matched < len(wards):
        log.warning("Population matched only %d of %d wards",
                    matched, len(wards))
    return wt.people_beyond(wards, "pct_beyond_2km", "population",
                            "people_beyond_2km")


def analyse(wards, facilities, register, population):
    """Add one indicator column at a time, then join the tables."""
    wards["area_km2"] = (wards.area / 1_000_000).round(2)
    wards = wt.count_points(wards, facilities, "ward_name", "facilities")
    wards = wt.nearest_distance_km(wards, facilities, "nearest_km")
    wards = wt.percent_beyond(wards, facilities, REACH_M, "pct_beyond_2km")
    for out_col, (path, decimals) in RASTERS.items():
        wards = wt.zonal_mean(wards, path, out_col, decimals=decimals)

    wards = join_register(wards, register)
    if population is not None:
        wards = join_population(wards, population)
    wards = wt.classify_access(wards, "nearest_km", "access_class")
    wards = wards.drop(columns="join_key")
    log.info("Analysis complete")
    return wards


def check(wards, facilities, register):
    """Test results against things that must be true, and warn if not."""
    counted = wards["facilities"].sum()
    if counted != len(facilities):
        outside = len(facilities) - counted
        log.warning("%d facilities fall outside every ward", outside)
    else:
        log.info("Check passed: all %d facilities counted once", counted)

    pct = wards["pct_beyond_2km"]
    if ((pct < 0) | (pct > 100)).any():
        log.warning("Some percentages are outside 0 to 100")
    else:
        log.info("Check passed: every percentage is between 0 and 100")

    if wards["register_total"].sum() != len(register):
        log.warning("Register has %d rows but wards account for %d",
                    len(register), wards["register_total"].sum())
    else:
        log.info("Check passed: every register row landed in a ward")

    if wards["ward_name"].duplicated().any():
        log.warning("Duplicate ward names: counts and joins may be wrong")
    else:
        log.info("Check passed: every ward name is unique")


def export(wards, facilities):
    """Write the dataset, a table and a map into the outputs folder."""
    wards.to_file(OUT_DIR / "ward_indicators.gpkg", layer="ward_indicators")
    table = wards.drop(columns="geometry")
    table.to_csv(OUT_DIR / "ward_indicators.csv", index=False)

    fig, ax = plt.subplots(figsize=(7, 8))
    wards.plot(ax=ax, column="pct_beyond_2km", cmap="YlOrRd", legend=True,
               edgecolor="#037E8E", legend_kwds={"label": "% of ward beyond 2 km"})
    facilities.plot(ax=ax, color="#0B1F33", markersize=10)
    ax.set_title("Health facility reach by ward, Obio-Akpor LGA")
    ax.set_axis_off()
    fig.savefig(OUT_DIR / "facility_reach_map.png", dpi=150, bbox_inches="tight")
    log.info("Wrote outputs to %s", OUT_DIR)


def main():
    """Run the stages in order: this is the table of contents."""
    start = time.perf_counter()
    wards, facilities, register, population = load()
    wards, register, population = tidy(wards, register, population)
    wards, facilities = prepare(wards, facilities)
    wards = analyse(wards, facilities, register, population)
    check(wards, facilities, register)
    export(wards, facilities)
    log.info("Pipeline finished in %.1f seconds", time.perf_counter() - start)


if __name__ == "__main__":
    main()
