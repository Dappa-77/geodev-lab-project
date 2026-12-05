# Month 3: Geospatial Python and automation

## The question
Which wards in Obio-Akpor LGA are furthest from a health facility, and how much of each ward lies beyond 2 km of one?

## What the pipeline does
`month-03/week-14/pipeline.py` turns raw ward, facility and raster data into one analysis-ready ward dataset in five stages, using functions from `my_lga_tools.py`:

1. **Load:** read the ward polygons, facility points, facility register table and NDVI raster, refusing any layer that is empty or has no CRS.
2. **Prepare:** reproject everything to EPSG:32632 (UTM 32N) and repair invalid geometry.
3. **Analyse:** add area, facilities per ward, distance from the ward centre to the nearest facility, percent of each ward beyond 2 km of any facility, mean NDVI, and an access class (Good, Moderate or Poor). Join a per-ward summary of the facility register by ward number.
4. **Check:** log a warning if facilities fall outside every ward, if a percentage leaves 0 to 100, if register rows do not land in a ward, or if ward names repeat.
5. **Export:** write a GeoPackage, a CSV, a map PNG and a log.

`my_lga_tools.py` also holds three functions I wrote myself: `ward_number` (matches "Obio/Akpor 14" in the register to "Obward 14" in the ward layer), `classify_access` and `people_beyond` (ready for when a ward population table is added).

## How to run it
1. Clone the repository and run `uv sync` to install the environment.
2. Put the input files in place (see Inputs below).
3. From the repository root: `uv run month-03/week-14/my_pipeline.py`

## Inputs
| File | Source | Notes |
|---|---|---|
|  `mydata/ObioAkpor.gpkg` | INEC ward boundaries (the layer's `source` field), 2019 | 17 wards, EPSG:4326, name column `wardname` |
|  `mydata/Hospital_in_obioakpor.gpkg` | Health facility points, NHFR / GRID3 eHealth records, last updated 2024-11-11 | 111 points, EPSG:4326 |
|  `mydata/Hospital_in_obioakpor.csv` | The same 111 facilities as a table | `ward` holds labels like "Obio/Akpor 14"; one row does not match any ward |
| `data/processed/my_ndvi.tif` | week 12 | EPSG:32632 |


## Outputs
| File | What it holds |
|---|---|
| `month-03/week-14/outputs/ward_indicators.gpkg` | Ward polygons with every indicator |
| `month-03/week-14/outputs/ward_indicators.csv` | The same table without geometry |
| `month-03/week-14/outputs/facility_reach_map.png` | Map of the percent of each ward beyond 2 km, with facility points |
| `month-03/week-14/outputs/pipeline.log` | What ran, row counts and check results |

## Findings
Across 17 wards and 111 facilities, access is good in most of the LGA: 13 wards are classed Good, 3 Moderate and 1 Poor, and in 12 wards none of the area is more than 2 km from a facility (Obward 2 has 0.1%). The exceptions are Obward 3, with 58.1% of its 51.05 km² beyond 2 km and its centre 2.94 km from the nearest facility, and Obward 9, the only ward marked non-urban, with 51.4% beyond 2 km and 1 facility in 22.2 km². Obward 13 (12.9%) and Obward 16 (7.7%) are smaller gaps. Mean NDVI runs from 0.19 to 0.31 and is highest in Obward 3 (0.309) and Obward 9 (0.307), the two wards with the least facility coverage, which suggests more open or vegetated land there; with 17 wards this is a pattern to look at, not a test.

## Limitations
- **Distance is straight-line.** It ignores roads, rivers, flooding and traffic, so real travel time to a facility can be much longer than the number shows.
- **It measures area, not people.** No ward population table was available, so land with no one living on it counts the same as a dense neighbourhood, and I cannot say how many people live beyond 2 km. The `people_beyond` function is ready if a trusted population source is found.
- **Nearest distance is measured from the ward centre,** which may sit far from where people live. The access class thresholds (1 km and 2.5 km) are my own choice, so Obward 9 is "Moderate" even though over half its area is beyond 2 km.
- **All facilities count equally.** The 111 points mix facility types and many have unknown ownership; nothing here measures capacity, staffing or opening hours, and the records may be out of date.
- **The register and the map disagree in places.** For example Obward 6 has 1 mapped facility but 5 in the register, and Obward 1 has 1 mapped against 3. One register row matches no ward. I used the mapped (spatial) counts for the distance indicators.
- **NDVI describes vegetation, not access.** A ward mean hides variation inside the ward.
- **Seventeen wards is a small sample,** so patterns across wards are descriptive only.

## Weekly work
- [Week 10](month-03/week-10/) GeoPandas
- [Week 11](month-03/week-11/) CRS and spatial operations
- [Week 12](month-03/week-12/) Rasters
- [Week 13](month-03/week-13/) Batch processing
- [Week 14](month-03/week-14/) Pipeline

