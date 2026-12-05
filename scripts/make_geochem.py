"""Backup of Lanbai's Phase 2 package: geochem_clean.parquet, regions.gpkg and element_selection.md.

Steps (Guide Lanbai, steps 1-5):
    1. Read the deep-soil (S) aqua regia and fire assay CSVs and join them on the sample number.
    2. Replace values below the detection limit (DL) with half the DL and flag them (<el>_bdl).
    3. log10-transform every element (<el>_log, the model target).
    4. Keep elements with at most half of the samples below DL (As and Au are always kept).
    5. Draw the four study regions from the 1:250k bedrock geology and flag every sample.

Usage (from the repo folder):
    python scripts/make_geochem.py
"""

from pathlib import Path  # handles file paths

import geopandas as gpd  # vector layers
import numpy as np  # arrays and log10
import pandas as pd  # tables

ROOT = Path(__file__).resolve().parents[1]  # repo folder
SOIL = ROOT / "data" / "raw" / "04_RuralSoilSurvey"  # Tellus soil files
GEOLOGY = ROOT / "data" / "raw" / "01_NorthernIrelandData" / "01_GeologyMap250K" / "ni_250k_bedrock_geology_polygons.gpkg"
BOUNDARY = ROOT / "data" / "raw" / "01_NorthernIrelandData" / "02_NorthernIrelandBDY" / "Dissolved" / "NI_AR_Boundary.shp"
OUT = ROOT / "data" / "processed"  # hand-over folder
DOCS = ROOT / "docs"  # element_selection.md goes here (data/processed is not in git)
CRS = "EPSG:29902"  # team CRS

# Elements, their source and detection limit, from tellusmethodologyanddetectionlimits.pdf
# (Table 4: aqua regia, mg/kg; Table 3: fire assay, ug/kg = ppb, revised limits in brackets used)
ELEMENTS = {
    # element: (source table, column in the CSV, detection limit, unit, region)
    "as": ("aqua", "As", 0.10, "mg/kg", "nw"),  # arsenic: gold pathfinder
    "au": ("fire", "Auppb", 2.0, "ppb", "nw"),  # gold (fire assay, revised DL 2.0 ppb)
    "cu": ("aqua", "Cu", 0.50, "mg/kg", "se"),  # copper
    "pb": ("aqua", "Pb", 0.20, "mg/kg", "se"),  # lead
    "zn": ("aqua", "Zn", 1.00, "mg/kg", "se"),  # zinc
    "ni": ("aqua", "Ni", 0.50, "mg/kg", "ne"),  # nickel
    "cr": ("aqua", "Cr", 1.00, "mg/kg", "ne"),  # chromium
    "pt": ("fire", "Ptppb", 1.2, "ppb", "mafic"),  # platinum (revised DL 1.2 ppb)
    "pd": ("fire", "Pdppb", 1.1, "ppb", "mafic"),  # palladium (revised DL 1.1 ppb)
}
ALWAYS_KEEP = {"as", "au"}  # required by the data contract
MAX_PCT_BDL = 50.0  # drop an element if more than half of its samples are below DL

MAFIC_ROCKS = ["BASALT", "MICROGABBRO", "GABBRO", "METABASALTIC-ROCK", "SERPENTINITE"]  # mafic rock types in the map


def read_soils():
    """Join the S-horizon aqua regia and fire assay tables on the sample number."""
    aqua = pd.read_csv(SOIL / "regionalsoilssaquaregiahdl.csv", encoding="latin1")  # 6,867 deep soils
    fire = pd.read_csv(SOIL / "regionalsoilssfireassayaupge.csv", encoding="latin1")  # 6,848 deep soils
    aqua = aqua.rename(columns={"Sample_Number": "sample_id"})  # same id name in both tables
    fire = fire.rename(columns={"Sample_Ide": "sample_id"})  # same id name in both tables
    soils = aqua.merge(fire[["sample_id", "Auppb", "Ptppb", "Pdppb"]], on="sample_id", how="inner",  # only samples in both
                       validate="one_to_one")  # stop if an id appears twice
    soils["sample_id"] = soils["sample_id"].astype(str)  # contract: string id, e.g. "554401"
    soils["x"] = soils["Easting"].astype("float64")  # Irish Grid easting (m)
    soils["y"] = soils["Northing"].astype("float64")  # Irish Grid northing (m)
    print(f"aqua regia {len(aqua)}, fire assay {len(fire)}, joined {len(soils)} samples")  # summary
    return soils  # joined table


def clean_elements(soils):
    """Half-DL substitution, log10 and the below-DL flag for every element."""
    out = pd.DataFrame({"sample_id": soils["sample_id"], "x": soils["x"], "y": soils["y"]})  # fixed columns first
    rows = []  # one row per element for element_selection.md
    for el, (_source, col, dl, unit, region) in ELEMENTS.items():  # every candidate element
        value = pd.to_numeric(soils[col], errors="coerce")  # numbers; text codes become NaN
        bdl = (value < dl) | value.isna()  # below DL (fire assay reports these as small or negative numbers)
        raw = value.where(~bdl, dl / 2)  # replace below-DL values with half the DL
        pct_bdl = float(bdl.mean() * 100)  # share of samples below DL
        used = el in ALWAYS_KEEP or pct_bdl <= MAX_PCT_BDL  # selection rule
        if used:  # keep the three columns of this element
            out[f"{el}_raw"] = raw.astype("float32")  # concentration after half-DL substitution
            out[f"{el}_log"] = np.log10(raw).astype("float32")  # log10, the model target
            out[f"{el}_bdl"] = bdl.astype(bool)  # True if the original value was below DL
        if el in ALWAYS_KEEP and pct_bdl > MAX_PCT_BDL:  # kept only because the contract requires it
            reason = f"required by the contract; {pct_bdl:.0f}% below DL, so model only samples above DL"
        elif used:  # normal keep
            reason = "at most half of the samples below DL"
        else:  # dropped
            reason = "more than half of the samples below DL"
        rows.append({"element": el, "units": unit, "dl": dl, "pct_bdl": round(pct_bdl, 1),  # selection table
                     "used": used, "region": region, "reason": reason})
    return out, pd.DataFrame(rows)  # clean table and selection table


def make_regions():
    """Four study regions from the bedrock geology, clipped to Northern Ireland."""
    geo = gpd.read_file(GEOLOGY, layer="NI_250k_Bedrock_Geology_Polygons").to_crs(CRS)  # bedrock map
    land = gpd.read_file(BOUNDARY).to_crs(CRS).union_all()  # Northern Ireland outline
    x = geo.geometry.centroid.x  # easting of each polygon centre
    pick = {
        "nw": (geo["MAX_ERA"] == "NEOPROTEROZOIC") & (x < 290_000),  # Dalradian of the Sperrins and Lack inlier
        "se": geo["MAX_PERIOD"].isin(["ORDOVICIAN", "SILURIAN"]) & (x > 290_000),  # Down-Armagh greywackes
        "ne": (geo["MAX_PERIOD"] == "PALAEOGENE") & (geo["RCS_D"] == "BASALT"),  # Antrim basalts
        "mafic": geo["RCS_D"].isin(MAFIC_ROCKS),  # every mafic rock type (overlaps ne)
    }
    shapes = []  # one shape per region
    for mask in pick.values():  # build each region
        shape = geo.loc[mask].union_all()  # dissolve the selected polygons
        shape = shape.buffer(500).buffer(-500)  # close small gaps and slivers (500 m)
        shape = shape.intersection(land).simplify(50)  # clip to land and simplify (50 m) to keep the file small
        shapes.append(shape)  # store
    regions = gpd.GeoDataFrame({"region": list(pick)}, geometry=shapes, crs=CRS)  # one row per region
    for name, shape in zip(regions["region"], regions.geometry, strict=True):  # summary
        print(f"region {name}: {shape.area / 1e6:.0f} km2")  # area of each region
    return regions  # four polygons


def flag_regions(clean, regions):
    """Add in_nw, in_se, in_ne and in_mafic: True if the sample is inside that region."""
    pts = gpd.GeoSeries(gpd.points_from_xy(clean["x"], clean["y"]), crs=CRS)  # samples as points
    for name, shape in zip(regions["region"], regions.geometry, strict=True):  # every region
        clean[f"in_{name}"] = pts.within(shape).to_numpy()  # True inside the region
    return clean  # table with region flags


def write_selection(selection, clean):
    """Write docs/element_selection.md."""
    counts = {r: int(clean[f"in_{r}"].sum()) for r in ["nw", "se", "ne", "mafic"]}  # samples per region
    lines = [
        "# Element selection (backup of Lanbai's task #6)",
        "",
        "Source: Tellus deep soils (S horizon, 35-50 cm): `regionalsoilssaquaregiahdl.csv` (aqua regia, mg/kg)",
        "and `regionalsoilssfireassayaupge.csv` (fire assay, ppb), inner-joined on the sample number.",
        "Detection limits: `tellusmethodologyanddetectionlimits.pdf`,",
        "Table 4 (aqua regia) and Table 3 (fire assay, revised limits).",
        "Values below DL (including negative fire-assay readings) are replaced by half the DL. Targets are log10.",
        "Made by `scripts/make_geochem.py`.",
        "",
        "| element | units | dl | pct_bdl | used | region | reason |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in selection.itertuples():  # one table row per element
        lines.append(f"| {r.element} | {r.units} | {r.dl} | {r.pct_bdl} | {r.used} | {r.region} | {r.reason} |")
    lines += ["", "Regions (from the 1:250k bedrock geology, clipped to Northern Ireland, see `regions.gpkg`):", ""]
    lines += [
        f"- `nw`: Dalradian (Neoproterozoic) rocks west of 290 km E: Sperrins and Lack inlier, {counts['nw']} samples",
        f"- `se`: Ordovician and Silurian rocks east of 290 km E (Down, Armagh), {counts['se']} samples",
        f"- `ne`: Palaeogene Antrim basalts, {counts['ne']} samples",
        f"- `mafic`: basalt, gabbro, microgabbro, metabasalt and serpentinite, {counts['mafic']} samples",
    ]
    (DOCS / "element_selection.md").write_text("\n".join(lines) + "\n")  # save


if __name__ == "__main__":  # run only when called as a script
    soils = read_soils()  # 1. read and join
    clean, selection = clean_elements(soils)  # 2-4. clean and select
    regions = make_regions()  # 5a. regions
    clean = flag_regions(clean, regions)  # 5b. region flags
    fixed = ["sample_id", "x", "y", "in_nw", "in_se", "in_ne", "in_mafic"]  # contract order
    clean = clean[fixed + [c for c in clean.columns if c not in fixed]]  # fixed columns first
    clean["sample_id"] = clean["sample_id"].astype("string")  # contract: string
    clean.to_parquet(OUT / "geochem_clean.parquet", index=False)  # save the table
    regions.to_file(OUT / "merged_feature_analysis.gpkg", layer="regions", driver="GPKG")  # layer name = file name
    write_selection(selection, clean)  # save the selection table
    print(selection.to_string(index=False))  # show the selection
