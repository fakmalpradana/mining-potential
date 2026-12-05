# Element selection (backup of Lanbai's task #6)

Source: Tellus deep soils (S horizon, 35-50 cm): `regionalsoilssaquaregiahdl.csv` (aqua regia, mg/kg)
and `regionalsoilssfireassayaupge.csv` (fire assay, ppb), inner-joined on the sample number.
Detection limits: `tellusmethodologyanddetectionlimits.pdf`,
Table 4 (aqua regia) and Table 3 (fire assay, revised limits).
Values below DL (including negative fire-assay readings) are replaced by half the DL. Targets are log10.
Made by `scripts/make_geochem.py`.

| element | units | dl | pct_bdl | used | region | reason |
| --- | --- | --- | --- | --- | --- | --- |
| as | mg/kg | 0.1 | 5.4 | True | nw | at most half of the samples below DL |
| au | ppb | 2.0 | 73.4 | True | nw | required by the contract; 73% below DL, so model only samples above DL |
| cu | mg/kg | 0.5 | 0.0 | True | se | at most half of the samples below DL |
| pb | mg/kg | 0.2 | 0.0 | True | se | at most half of the samples below DL |
| zn | mg/kg | 1.0 | 0.0 | True | se | at most half of the samples below DL |
| ni | mg/kg | 0.5 | 0.0 | True | ne | at most half of the samples below DL |
| cr | mg/kg | 1.0 | 2.5 | True | ne | at most half of the samples below DL |
| pt | ppb | 1.2 | 71.5 | False | mafic | more than half of the samples below DL |
| pd | ppb | 1.1 | 87.7 | False | mafic | more than half of the samples below DL |

Regions (from the 1:250k bedrock geology, clipped to Northern Ireland, see `regions.gpkg`):

- `nw`: Dalradian (Neoproterozoic) rocks west of 290 km E: Sperrins and Lack inlier, 933 samples
- `se`: Ordovician and Silurian rocks east of 290 km E (Down, Armagh), 1217 samples
- `ne`: Palaeogene Antrim basalts, 1713 samples
- `mafic`: basalt, gabbro, microgabbro, metabasalt and serpentinite, 1889 samples
