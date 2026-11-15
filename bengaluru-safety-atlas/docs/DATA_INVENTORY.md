# Dataset inventory (Phase 1/2) — from prior knowledge, NOT re-verified in November 2026. Check each link and licence before use.

| Source | What it has | Resolution | Use in Atlas |
|---|---|---|---|
| NCRB "Crime in India" (ncrb.gov.in, data.gov.in) | IPC/BNS offence counts incl. crimes against women, children; Bengaluru appears as one of the metro cities | City | Context only. Cannot be assigned to wards. |
| Bengaluru City Police / Karnataka State Police annual reports and press releases | Citywide and sometimes police-station crime tables | City, sometimes police station | Police-station rows if a published table exists; needs station boundary + crosswalk |
| Bengaluru Traffic Police, Karnataka road accident reports, MoRTH "Road Accidents in India" | Accidents, fatalities, categories | City / traffic police station; MoRTH is state/city | Road layer at traffic-station level if available |
| OpenCity (data.opencity.in) | Ward boundaries, some police-station and civic datasets | Ward | Boundaries; check licence per dataset |
| Census 2011 ward populations (projected) | Population, sex split | Ward | Denominator (projection method must be documented) |
| OpenStreetMap via Overpass (ODbL) | Bus stops, hospitals, police stations, parks; street lamps and CCTV only sparsely | Point | Infrastructure layer; sparse tags are NOT evidence of absence |
| BMTC / BMRCL stop and station data | Routes, stops, stations | Point | Transit accessibility |

Key finding: to my knowledge no open dataset publishes **ward- or neighbourhood-level** counts of crime or crimes against women
for Bengaluru. Individual FIR lookups exist but are personal records and must not be scraped. Expect most areas to render as
UNKNOWN until police-station-level tables are obtained (published reports, or an RTI request answered in public form).
Also check boundary changes: Bengaluru's civic body was restructured into the Greater Bengaluru Authority in 2025, so ward
boundaries are versioned in the schema (`boundary_version`).
