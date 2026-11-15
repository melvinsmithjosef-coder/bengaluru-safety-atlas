# Loading real data

The tools below are tested on synthetic geometry only. Run them on your real files and read every warning.

## 1. Ward boundaries and population
1. Get a ward boundary file for the ward set you want to use (OpenCity or the civic body; check the licence). Convert to WGS84 GeoJSON if needed: `ogr2ogr -f GeoJSON -t_srs EPSG:4326 wards.geojson wards.shp`.
2. Make a population CSV (`data/templates/population_template.csv`): ward number, population, optional female population, year. Census 2011 numbers on today's boundaries are only an approximation; if you project them, write down how.
3. `python -m pipeline.import_boundaries --in wards.geojson --name-field <name column> --ward-field <ward no column> --population pop.csv --out data/raw/areas.geojson`
   It rejects open rings, duplicate ids and coordinates outside Bengaluru (wrong CRS), and warns about wards without population (those will show as unknown).
4. Ward boundaries were being restructured in 2025, so record which version you used in `sources.json`.

## 2. Incident counts
Fill `data/templates/incidents_template.csv`, one row per unit, layer, category, year and source:

`unit_id,resolution,layer,category,year,count,source_id,published`

- `resolution` is `ward` or `police_station`. City or district totals are rejected on purpose.
- Use category names from `data/categories.json`. Map both IPC and BNS sections to the same name (FIRs from 1 July 2024 are BNS).
- Counts are registered cases, whole numbers. Never put names, FIR numbers or addresses in any file.
- POCSO counts are only accepted at police-station level or coarser.
- Add every source to `sources.json` (`data/templates/sources_template.csv.txt` lists the fields).

## 3. Police-station data to wards
If counts are per police station, get station jurisdiction polygons and run
`python -m pipeline.build_crosswalk --units stations.geojson --unit-field <station name column> --weight population --out data/raw/crosswalk.csv`.
Counts are then split across wards by overlap. This is an assumption, so those areas get lower confidence. If stations can't be
mapped to wards at all, leave the data out; do not guess.

## 4. Check, score, publish
```
python -m pipeline.validate_incidents --areas data/raw/areas.geojson --incidents data/raw/incidents.csv --sources data/raw/sources.json --crosswalk data/raw/crosswalk.csv
python -m pipeline.run --areas ... --incidents ... --sources ... --crosswalk ... --out data/processed/atlas.json
```
Fix every ERROR. Read warnings. Look at how many areas come out grey: that number is the honest coverage of your data.
Then rebuild the Docker image (see README) so the API serves the new file.

## Asking the police for data (RTI)
Station-wise statistics are often not published, but they may be released under the RTI Act. Draft (edit and send to the Public
Information Officer of Bengaluru City Police, with the prescribed fee):

> Please provide, in electronic spreadsheet form, police-station-wise counts of **registered cases** for each calendar year 2021 to 2025:
> (a) total cases by offence head; (b) offences against women by section (IPC 354, 354A, 354C, 354D, 376 and the corresponding BNS sections 74, 75, 77, 78, 64);
> (c) road accidents by severity (fatal, grievous, minor). Please also provide the list of police stations with their jurisdiction maps or ward-wise coverage.
> I do not request any personal details of victims, complainants or accused.

Keep the reply and the date you received it; it becomes the `published` date and a source entry.
