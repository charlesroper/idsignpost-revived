# NBN, JNCC and EUNIS licence review

Accessed 7 and 8 December 2026.

This is a research record, not legal advice. It feeds issue #31 for NBN Atlas and issue #29 for JNCC and EUNIS. The register, taxonomy, test and issue changes it supports are made in issue #31 for NBN and JNCC and issue #29 for EUNIS.

## Question

Can the third-party taxonomy labels and habitat references behind `taxonomy.json` be used in this repository's database, classifier prompts and exports under the terms of:

1. NBN Atlas, for taxon group labels and the marine habitat reference;
2. JNCC, for the Marine Habitat Classification for Britain and Ireland (MHC) v22.04 reference;
3. EUNIS, for the habitat classification proposed as the UKHab replacement in issue #29?

For each source: what is the exact licence, who owns the rights, does it cover AI or database use, and what must a human confirm before `licence_status` changes?

## Sources and access

Live sources were fetched on 7 and 8 December 2026. Where a live page was unavailable, the exact official URL was read from the Internet Archive and the capture timestamp is recorded. Archive content is evidence of the page at capture time, not of the live page today.

| Ref | Source | Primary URL | Access or capture |
| --- | --- | --- | --- |
| N1 | NBN Atlas Terms of Use | https://nbnatlas.freshdesk.com/support/solutions/articles/201000131927-nbn-atlas-terms-of-use | Live, 7 Dec 2026 |
| N2 | NBN Atlas data licences | https://nbnatlas.freshdesk.com/support/solutions/articles/201000131300-nbn-atlas-data-licences | Live, 7 Dec 2026 |
| N3 | NBN Atlas commercial and non-commercial use | https://nbnatlas.freshdesk.com/support/solutions/articles/201000131302-commercial-and-non-commercial-use | Live, 7 Dec 2026 |
| N4 | NBN Atlas species API guidance, January 2025 | https://docs.nbnatlas.org/wp-content/uploads/2024/12/Species_Profiles_ws_guidance_vers_Jan25.pdf | Live PDF, 7 Dec 2026 |
| N5 | NBN species-ws indexed fields spreadsheet | https://docs.nbnatlas.org/wp-content/uploads/2024/07/Species-ws_indexed_fields.xlsx | Internet Archive capture 2025-05-01 17:40:08, because the live URL served a bot challenge on 7 Dec 2026 |
| N6 | NBN species search facet `taxonGroup_s` | https://species-ws.nbnatlas.org/search?q=*:*&fq=idxtype:TAXON&facets=taxonGroup_s&pageSize=0 | Live API, 7 Dec 2026 |
| N7 | NBN species search facet `speciesGroup` | https://species-ws.nbnatlas.org/search?q=*:*&fq=idxtype:TAXON&facets=speciesGroup&pageSize=0 | Live API, 7 Dec 2026 |
| N8 | NBN species search facet `habitat_m_s` | https://species-ws.nbnatlas.org/search?q=*:*&fq=idxtype:TAXON&facets=habitat_m_s&pageSize=0 | Live API, 7 Dec 2026 |
| N9 | NBN species search facet `habitat_s` | https://species-ws.nbnatlas.org/search?q=*:*&fq=idxtype:TAXON&facets=habitat_s&pageSize=0 | Live API, 7 Dec 2026 |
| N10 | UKSI Simplified Copy metadata | https://data.nhm.ac.uk/dataset/uk-species-inventory-simplified-copy | CKAN API, 7 Dec 2026 |
| N11 | UKSI DOI metadata | https://doi.org/10.5519/0070624 and https://api.datacite.org/dois/10.5519/0070624 | DataCite API, 7 Dec 2026 |
| J1 | MHC microsite | https://mhc.jncc.gov.uk/ | Live, 7 Dec 2026 |
| J2 | MHC About and citation | https://mhc.jncc.gov.uk/about/ | Live, 7 Dec 2026 |
| J3 | JNCC Resource Hub record for MHC 22.04 overview | https://jncc.gov.uk/resources/f9a6a2be-e6be-4f7f-8605-28c1b4062658 | Live, 7 Dec 2026 |
| J4 | JNCC Open data page | https://jncc.gov.uk/about-jncc/corporate-information/open-data | Live, 7 Dec 2026 |
| J5 | JNCC Open Data Policy v1.0 full text | https://data.jncc.gov.uk/data/d6381e39-baa4-4f12-93d7-fa16dd3600b8/JNCC-OpenData-Policy-v1.0.htm | Live, 7 Dec 2026 |
| J6 | Data.gov.uk MHC metadata | https://data.gov.uk/dataset/marine-habitat-classification-for-britain-and-ireland and https://data.gov.uk/api/3/action/package_show?id=marine-habitat-classification-for-britain-and-ireland | CKAN API, 7 Dec 2026 |
| J7 | Resource Hub MHC service record | https://jncc.gov.uk/resources/c1be5bce-e6d9-4584-97e4-6d5d189751a2 | Live, 7 Dec 2026 |
| E1 | EEA Datahub item, EUNIS habitat classification and crosswalks (tabular data) | https://www.eea.europa.eu/en/datahub/datahubitem-view/638330ea-90e6-4e41-81ea-e70f25ae7117 | Internet Archive capture 2026-06-16 18:26:58, because the live page returned HTTP 504 on 7 Dec 2026 |
| E2 | SDI record, EUNIS 2012 tabular | https://sdi.eea.europa.eu/catalogue/srv/api/records/566bf5a0-e41a-48e3-912a-3ec0767da310?language=all | Internet Archive capture 2026-03-23 10:16:10, because the live SDI returned the EEA service disruption page on 7 Dec 2026 |
| E3 | SDI record, EUNIS terrestrial review 2021 | https://sdi.eea.europa.eu/catalogue/srv/api/records/bfe4c237-e378-4a83-ab21-b3807f96c2e2?language=all | Internet Archive capture 2025-12-24 05:31:36, same reason |
| E4 | SDI record, EUNIS marine review 2022 | https://sdi.eea.europa.eu/catalogue/srv/api/records/8a5eccda-e6ea-4018-a373-5c76a8eeec78?language=all | Internet Archive capture 2025-12-24 07:01:00, same reason |
| E5 | EEA legal notice | https://www.eea.europa.eu/en/legal-notice | Live, 7 Dec 2026 |
| E6 | BISE, EUNIS habitat types hierarchical view 2021/2022 | https://biodiversity.europa.eu/resources/search-habitat/eunis-habitat-types-hierarchical-view-2021-2022 | Internet Archive capture 2026-08-15 19:14:58, because the live page returned HTTP 503 on 8 Dec 2026 |
| E7 | EUNIS factsheet, C1 Surface standing waters | https://eunis.eea.europa.eu/habitats/66 | Internet Archive capture 2025-11-17 20:35:43, because EEA services returned the temporary disruption page on 8 Dec 2026 |
| E8 | EUNIS factsheet, C2 Surface running waters | https://eunis.eea.europa.eu/habitats/79 | Internet Archive capture 2025-04-26 03:04:35, same reason |
| E9 | EUNIS factsheet, V1 Arable land and market gardens | https://eunis.eea.europa.eu/habitats/23467 | Internet Archive capture 2024-09-16 13:12:53, same reason |
| E10 | EUNIS factsheet, V2 Cultivated areas of gardens and parks | https://eunis.eea.europa.eu/habitats/23484 | Internet Archive capture 2026-05-11 12:57:09, same reason |
| E11 | EUNIS factsheet, MA1 Littoral rock | https://eunis.eea.europa.eu/habitats/30001 | Internet Archive capture 2026-06-07 00:24:41, same reason |
| E12 | EUNIS factsheet, V4 Hedgerows | https://eunis.eea.europa.eu/habitats/23523 | Internet Archive capture 2022-09-28 12:50:31, same reason |
| E13 | EUNIS factsheet, C3 Littoral zone of inland surface waterbodies | https://eunis.eea.europa.eu/habitats/268 | Internet Archive capture 2024-08-14 18:06:27, same reason |

## Finding: NBN Atlas

### The live API fields

The `taxonGroup_s` facet response lists 100 values on 7 December 2026, including `bird` (2,446), `insect - moth` (4,582), `fungus` (20,388) and `flowering plant` (11,818). The API may cap a long facet list, so "100" is the number returned, not proof that no other values exist. The `speciesGroup` facet returns exactly 14 values: Insects, Fungi, Plants, Crustaceans, Chromista, Worms, Molluscs, Birds, Fishes, Spiders and allies, Mammals, Myriapods, Reptiles, and Amphibians. The `habitat_m_s` facet returns exactly three values: `terrestrial` (83,796), `marine` (21,111) and `freshwater` (8,278). The `habitat_s` facet returns seven values: `terrestrial`, `marine`, `terrestrial/freshwater`, `freshwater`, `marine/terrestrial`, `marine/terrestrial/freshwater` and `marine/freshwater`.

Sources: N6, N7, N8 and N9 (URLs in the table above).

There is no field called `realm` in the species search API. Neither the API guidance PDF (N4) nor the indexed fields spreadsheet (N5) contains the word "realm". The phrase "NBN Atlas marine realm" in `taxonomy.json` is therefore not an NBN field name. The nearest real field is `habitat_m_s` with the value `marine`, or the older `habitat_s` with the value `marine`. "Realm" is UKHab level 1 terminology, not NBN terminology.

One live taxon result also reports `"infoSourceName": "UKSI"`, which shows the species dictionary behind the API is UKSI (N8).

### Where the labels come from

The NBN API guidance PDF says the species search can return "Atlas species groups, and UKSI taxon groups and habitat groups" (N4). Its field list says:

- `taxonGroup_s` "Taxon group which the taxa has been assigned to" (N4)
- `speciesGroup` "Species groups used on the NBN Atlas (not derived from the UKSI)" (N4)
- `habitat_s` "Habitat group which taxa has been assigned to" (N4)

The indexed fields spreadsheet is more explicit (N5):

- `taxonGroup_s`: "See 'Taxon group' filters (derived from UKSI) on the page"
- `speciesGroup`: "See 'Lifeforms' filters on this page"
- `habitat_m_s`: "Search by habitat type. Types are terrestrial, marine, and freshwater (derived from UKSI)."

Finding: `taxonGroup_s` and `habitat_m_s` are UKSI-derived. `speciesGroup` is NBN's own 14-value "Lifeforms" layer and is explicitly not derived from UKSI. The guidance PDF documents `habitat_s` while the spreadsheet documents `habitat_m_s`; both exist live, and both are UKSI-derived habitat groups. The snapshot of `taxonGroup_s` values used by the taxonomy tests is stored in [`../../src/idsignpost/data/uksi-taxon-groups.json`](../../src/idsignpost/data/uksi-taxon-groups.json), captured on 7 December 2026.

### Licence position

The NBN Atlas Terms of Use define Content broadly, including taxonomy (N1):

> "biodiversity related information such as species names, morphology, taxonomy, behaviour, habitat, annotations, occurrence/sighting data, geospatial/location data, records, metadata; databases, datasets."

The Terms do not grant a blanket reuse licence. They defer to per-dataset terms (N1):

> "Content that you access through the NBN Atlas website may also be subject to specific terms and conditions imposed by a Data Partner (Data Partner Terms). These Data Partner Terms may include certain licences to use the Content, such as Creative Commons licences."

> "If there is any inconsistency between these Terms of Use and the Data Partner Terms then the Data Partner Terms will prevail, but only to the extent that it applies to the particular Contents and to the extent necessary to resolve any conflict."

> "A single page on the NBN Atlas website may be made up of many different datasets, each covered by a different licence. You are required to check to see which licence applies to any portion(s) of the page or Content record you wish to use and abide by any restrictions on the Content."

The Terms also assert IPR (N1):

> "This Atlas website and its Content are protected by Intellectual Property Rights (IPR) law. IPR in this material resides with the Atlas or various other Data Partners or other third parties as may be indicated."

> "If you want to use Content otherwise than in accordance with the Data Partner's licence you need the approval or permission of the Data Partner."

The data licences page says "All occurrence records and images on the NBN Atlas are subject to licence conditions" and lists four licences that can apply: OGL, CC0, CC-BY and CC-BY-NC (N2). It describes CC-BY as usable "for any purpose, including commercial use" and CC-BY-NC as the same "except the data cannot be used for commercial purposes" (N2). It does not state a licence for the species dictionary labels themselves.

The commercial use guidance adds two clauses relevant here. Under its list of commercial uses it includes (N3):

> "Use on a third-party data aggregation website or app, even if that website or app is not in itself commercial"

> "Use for training artificial intelligence, machine learning models, large language models, or similar networks, algorithms, or systems"

That page is framed around CC-BY-NC data: "Data with a CC-BY-NC licence cannot be used for commercial purposes" and "Commercial use is defined as 'one primarily intended for or directed towards commercial advantage or monetary compensation'" (N3). It also notes that NC licences are non-exclusive, so a data provider can offer the same data under other terms (N3). The NBN Terms of Use themselves contain no AI, LLM, machine-learning, text-and-data-mining, scraping or aggregation clause; a full-text search of the fetched page found none.

The UKSI dataset metadata is the only explicit licence found for the labels' source (N10 and N11):

- NHM Data Portal: `license_id` `cc-by`, `license_title` "Creative Commons Attribution", `license_url` `http://www.opendefinition.org/licenses/cc-by`.
- DataCite DOI 10.5519/0070624: `rightsUri` `http://www.opendefinition.org/licenses/cc-by`, `rightsIdentifier` `cc-by`.

The NHM Data Portal and DataCite metadata do not state a version number for the UKSI CC BY licence. The Open Definition page they link to lists CC BY versions 1.0 to 4.0. The "4.0" in `docs/provenance/standards.json` comes from the GBIF-published UKSI checklist, `https://doi.org/10.15468/rm6pm4`, whose dataset metadata states `license: http://creativecommons.org/licenses/by/4.0/legalcode` and cites "Raper C (2023). United Kingdom Species Inventory (UKSI). Version 37.9. Natural History Museum." The Simplified Copy is the working data; the GBIF release is the versioned licence evidence.

### Finding for NBN

- `taxonGroup_s` and `habitat_m_s` (and `habitat_s`) are UKSI-derived fields. UKSI is published under Creative Commons Attribution (CC BY, version unstated).
- `speciesGroup` is NBN's own content, is not UKSI-derived, and has no open licence stated in the sources reviewed.
- NBN applies its Terms of Use to all Content and relies on per-dataset Data Partner Terms. There is no blanket NBN open licence.
- NBN's commercial guidance treats third-party aggregation and AI/LLM training as commercial uses. That matters for CC-BY-NC data and is evidence of NBN's policy view, not a licence term in the Terms of Use.
- "NBN Atlas marine realm" is not a real field. The taxonomy reference should be corrected to a UKSI-derived habitat group such as `habitat_m_s: marine` if that is what it means.

## Finding: JNCC

### The microsite

The MHC microsite contains the classification and the citation guidance. The About page says (J2):

> "JNCC (2022) The Marine Habitat Classification for Britain and Ireland Version 22.04. [Date accessed]. Available from: https://mhc.jncc.gov.uk/"

It also says "The current version (22.04) was released in 2022 following an update to the sublittoral sediment section" (J2).

The microsite home page, About page and Resources page state no licence. Their only rights statement is the footer (J1 and J2):

> "© Joint Nature Conservation Committee, Quay House, 2 East Station Road, Fletton Quays, Peterborough, PE2 8YY"

No licence link, licence metadata or OGL statement appears in the microsite HTML or HTTP headers.

### The Resource Hub record

The v22.04 Resource Hub record (J3) is titled "Marine Habitat Classification for Britain and Ireland (22.04): Overview of changes since MHCBI 15.03". It is a publication, not the classification itself. Its abstract says:

> "This document provides an overview of all changes in the current Marine Habitat Classification for Britain and Ireland (version 22.04) since the previous version (15.03)."

Its use constraint is:

> "Available under the Open Government Licence 3.0"

with metadata date 2023-03-01 (J3).

A separate Resource Hub record for the MHC service (J7), retrieved from the old `hub.jncc.gov.uk` asset link in the Data.gov.uk record, gives the citation for version 15.03 and says:

> "Limitations on public access: None"
> "Use constraints: None"

with metadata date 2020-01-31. "None" is not a licence grant.

### The Open Data Policy

The JNCC Open Data Policy says (J5):

> "By default JNCC open data should be provided under the latest version of the Open Government Licence (OGL). The current latest version of the OGL is Version 3."

The same policy also says (J5):

> "Nothing in this policy constitutes terms for use or re-use of any specific data."

The policy text itself is "JNCC © copyright 2018 and may be used under the terms of the Open Government Licence" (J5). The JNCC Open data page says the policy was released under OGL so other organisations can adapt it (J4).

### Data.gov.uk metadata

The Data.gov.uk record for "Marine Habitat Classification for Britain and Ireland" has `license_id: None`, `license_title: None` and `license_url: None` in its CKAN metadata, with `metadata_modified` 2020-02-01. Its only resource is the old Resource Hub page (J6). The record therefore declares no licence.

### Finding for JNCC

- OGL 3.0 is explicitly recorded for the Resource Hub "Overview of changes" document (J3).
- OGL 3.0 is also the default for JNCC open data under its policy (J5), but the policy says it does not set terms for any specific data.
- The MHC microsite classification content has no licence statement (J1 and J2).
- The Data.gov.uk metadata has no licence (J6), and the service record says use constraints None (J7).
- On the evidence, OGL 3.0 is established for the Resource Hub document only. It is not established for the microsite classification content.

## Finding: EUNIS

The live EEA Datahub page returned HTTP 504 on 7 December 2026 and the three SDI record pages returned the EEA "Temporary disruption to European Environment Agency online services" page. The findings below are from the Internet Archive captures listed in the source table (E1 to E4) and the live EEA legal notice (E5).

### The Datahub item

The captured Datahub item (E1) is titled "EUNIS habitat classification and crosswalks (tabular data)". It says "Published 28 Mar 2022" and "Last modified 28 Apr 2026". It lists the three tabular datasets: 2012 (published 15 Nov 2019), terrestrial review 2021 (published 15 Nov 2021) and marine review 2022 (published 28 Mar 2022). It gives "Organisation: WEnR" and "Temporal coverage: 2004 - ". It states no licence.

### The three SDI records

Each of the three SDI records has the same use-constraint string (E2, E3 and E4):

> "License CC-BY 4.0 ( https://creativecommons.org/licenses/by/4.0/). Copyright holder: European Environment Agency (EEA)."

Each also has access constraint "no limitations to public access" (E2, E3 and E4).

The records differ in title, version label and dates:

| Record | Title and version label | Publication date | Metadata creation | Metadata revision |
| --- | --- | --- | --- | --- |
| E2 | "EUNIS habitat classification 2012 (tabular) - version 1, 2019", edition 01.00, citation identifier `eea_t_eunis-hab_p_2004-on-going_v01_r00` | 2019-11-15 | 2023-08-24T06:38:29.162Z | 2025-10-09T10:51:22.510265Z |
| E3 | "EUNIS terrestrial habitat classification review (tabular) - version 1, Nov. 2021", edition 01.00, citation identifier `eea_t_eunis-hab-t_p_2004-on-going_v01_r00` | 2021-11-15 | 2023-03-21T10:47:30.984Z | 2025-10-09T11:12:39.731367Z |
| E4 | "EUNIS marine habitat classification review (tabular) - version 1, 2022", edition 01.00, citation identifier `eea_t_eunis-hab-m_p_2004-on-going_v01_r00` | 2022-03-28 | 2023-03-21T11:08:58.708Z | 2025-10-09T11:02:26.258872Z |

The 2012 record describes "codes, scientific names and revised descriptions" and says the 2012 revision mostly replaced Palaearctic or UK Marine habitat classification codes in descriptions with EUNIS equivalents (E2). The terrestrial record says it was "updated in January 2023 with some corrections" and includes cross-walks to Habitats Directive Annex I, the European Red List of Habitats, Bern Convention Resolution 4, MAES, IUCN ecosystems, Corine Land Cover and the EuroVeg Checklist 2016 Syntaxa (E3). The marine record says it covers benthic, pelagic and ice-associated habitats and includes crosswalks to Habitats Directive Annex I and the European Red List of Habitats (E4).

### The EEA legal notice

The EEA legal notice, "Modified 02 Jul 2026", says (E5):

> "Unless otherwise indicated, the European Environment Agency (EEA) is the owner of copyrights and database rights in this website and its contents, and EEA materials are published under the CC-BY license."

> "The re-use of certain data may be subject to different conditions, and if so, the item concerned is accompanied by a copyright mark or other mention of the specific conditions relating to it."

> "The above-mentioned permissions do not apply to content supplied by third parties. Therefore, for material where the copyright lies with a third party, one should consult the accompanying notice and seek permission for reproduction directly from the copyright holder."

The legal notice says "CC-BY" without a version. The SDI records are more specific and say CC-BY 4.0. The legal notice contains no AI, LLM or machine-learning clause.

### Finding for EUNIS

- The three EEA SDI records each state CC-BY 4.0 with the EEA as copyright holder, and no limitations on public access.
- The EEA legal notice is consistent but generic, and it expressly excludes third-party content.
- The Datahub item credits WEnR as the organisation, and the datasets include crosswalks to third-party typologies (Habitats Directive Annex I, European Red List, Bern Convention, MAES, IUCN, Corine, EuroVeg Checklist).
- The repository uses only the EUNIS level 1 and level 2 codes and names, not the crosswalk columns. Within that scope, the EEA CC BY 4.0 grant in the SDI records covers the material used. A future use of the crosswalk columns would need a separate rights check for WEnR or the typology owners.

### The current classification

The current EUNIS habitat classification is the 2021/2022 revision. The EEA publishes it as three tabular datasets: the 2012 classification (version 1, 2019), the terrestrial review (version 1, November 2021) and the marine review (version 1, 2022) (E1, E2, E3 and E4). BISE, the EEA biodiversity information platform, describes the current revision as the "2021/2022 version of the revised classification" and records that it covers all groups except inland waters (group P) and habitat complexes (Z) (E6). BISE labels the unrevised inland waters group P, while the published 2012 factsheets and datasets use C. Inland surface waters therefore remain at the 2012 classification amended 2019, with level 1 category C and level 2 categories C1, C2 and C3 (E7, E8 and E13).

Level 1 categories in the current classification:

| Code | Level 1 category | Dataset and status |
| --- | --- | --- |
| M | Marine benthic habitats | Marine review 2022 (E4, E11) |
| MH | Pelagic water column | Marine review 2022 (E4) |
| MJ | Ice-associated marine habitats | Marine review 2022 (E4) |
| N | Coastal habitats | Terrestrial review 2021 (E3, E6) |
| C | Inland surface waters | 2012 classification amended 2019, not revised (E6, E7, E8, E13) |
| Q | Wetlands | Terrestrial review 2021 (E3, E6) |
| R | Grasslands and lands dominated by forbs, mosses or lichens | Terrestrial review 2021 (E3, E6) |
| S | Heathland, scrub and tundra | Terrestrial review 2021 (E3, E6) |
| T | Forest and other wooded land | Terrestrial review 2021 (E3, E6) |
| U | Inland habitats with no or little soil and mostly with sparse vegetation | Terrestrial review 2021 (E3, E6) |
| V | Vegetated man-made habitats | Terrestrial review 2021, man-made group published in 2017 (E3, E9, E10) |
| Z | Habitat complexes | Not revised (E6) |

### Mapping the 11 habitat labels

The mapping keeps the public labels as curated browsing terms. It cites EUNIS level 1 and level 2 categories only and does not copy EUNIS definitions or descriptions. The table lists the level 2 categories used by the vocabulary, not the full hierarchy. E3 and E4 are the EEA SDI records for the tabular datasets that define the level 2 codes and names; E7 to E13 are EEA factsheets used to confirm the classes they cover. The machine-readable copy of this mapping is [`../../src/idsignpost/data/eunis-habitat-map.json`](../../src/idsignpost/data/eunis-habitat-map.json).

| Public label | EUNIS level 1 | EUNIS level 2 | `standard_ref` |
| --- | --- | --- | --- |
| Woodland | T Forest and other wooded land | T1 Deciduous broadleaved forest; T3 Coniferous forest; T4 Lines of trees, small anthropogenic forests, recently felled forest, early-stage forest and coppice | `EUNIS: T (Forest and other wooded land); Level 2: T1, T3, T4` |
| Hedgerows and scrub | S Heathland, scrub and tundra; V Vegetated man-made habitats | S3 Temperate and mediterranean-montane scrub; S9 Riverine and fen scrubs; V4 Hedgerows (E12) | `EUNIS: S, V (Heathland, scrub and tundra; Vegetated man-made habitats); Level 2: S3, S9, V4` |
| Grassland | R Grasslands and lands dominated by forbs, mosses or lichens | R1 Dry grasslands; R2 Mesic grasslands; R3 Seasonally wet and wet grasslands | `EUNIS: R (Grasslands and lands dominated by forbs, mosses or lichens); Level 2: R1, R2, R3` |
| Heathland and moorland | S Heathland, scrub and tundra | S4 Temperate shrub heathland | `EUNIS: S (Heathland, scrub and tundra); Level 2: S4` |
| Arable and horticulture | V Vegetated man-made habitats | V1 Arable land and market gardens; V6 Orchards and small planted woodlands | `EUNIS: V (Vegetated man-made habitats); Level 2: V1, V6` |
| Gardens and parks | V Vegetated man-made habitats | V2 Cultivated areas of gardens and parks | `EUNIS: V (Vegetated man-made habitats); Level 2: V2` |
| Fen, marsh and bog | Q Wetlands | Q1 Raised and blanket bogs; Q2 Valley mires, poor fens and transition mires; Q4 Base-rich fens and calcareous spring mires; Q5 Helophyte beds | `EUNIS: Q (Wetlands); Level 2: Q1, Q2, Q4, Q5` |
| Freshwater | C Inland surface waters | C1 Surface standing waters; C2 Surface running waters; C3 Littoral zone of inland surface waterbodies | `EUNIS: C (Inland surface waters); Level 2: C1, C2, C3` |
| Rocky shore | M Marine benthic habitats | MA1 Littoral rock | `EUNIS: M (Marine benthic habitats); Level 2: MA1` |
| Coastal and estuarine | N Coastal habitats; M Marine benthic habitats | N1 Coastal dunes and sandy shores; N2 Coastal shingle; N3 Rock cliffs, ledges and shores, including the supralittoral; MA2 Littoral biogenic habitat; MA5 Littoral sand; MA6 Littoral mud | `EUNIS: N, M (Coastal habitats; Marine benthic habitats); Level 2: N1, N2, N3, MA2, MA5, MA6` |
| Marine | M Marine benthic habitats; MH Pelagic water column | MB1-MB6 infralittoral; MC1-MC6 circalittoral; MD1-MD6 offshore circalittoral; ME1-ME6 upper bathyal; MF1-MF6 lower bathyal; MG1-MG6 abyssal; MH1-MHA pelagic water column | `EUNIS: M, MH (Marine benthic habitats; Pelagic water column); Level 2: MB1-MG6, MH1-MHA` |

The mapping is deliberately coarse:

- Woodland uses T1, T3 and T4 because EUNIS has no mixed woodland class, and T4 covers lines of trees, small woods, recently felled and early-stage stands and coppice.
- Arable and horticulture uses V1 and V6 because the label includes orchards as well as arable crops.
- Hedgerows and scrub needs both S and V because scrub is in S, while hedgerows are V4 in the revised man-made group; S9 covers riverine and fen scrub.
- Coastal and estuarine needs both N and M because dunes, shingle and cliffs are coastal (N), while saltmarsh and intertidal flats are marine littoral (MA2, MA5 and MA6).
- Marine uses level 2 ranges because listing all 36 subtidal benthic and 10 pelagic level 2 classes would add no browse value.
- Freshwater uses C because the 2021/2022 revision does not replace inland waters.

The required attribution is: "© European Environment Agency (EEA), EUNIS habitat classification, CC BY 4.0", with links to https://creativecommons.org/licenses/by/4.0/ and the Datahub source E1.

## Decision record

The decisions were confirmed on 7 December 2026 and recorded in [`../adr/0002-licence-driven-taxonomy-sources.md`](../adr/0002-licence-driven-taxonomy-sources.md).

- NBN Atlas is removed as a taxon source. The taxon labels are UKSI `taxonGroup_s`; the NBN entry is removed from the register, and the `standard_ref` values cite UKSI only. NBN's 14 `speciesGroup` labels are not used.
- JNCC is closed as superseded once issue #29 replaces the Marine reference with EUNIS. No OGL confirmation is needed if the reference is removed.
- EUNIS level 1 and level 2 references are approved under CC BY 4.0 with EEA attribution. The crosswalk columns are not used, so the WEnR and typology-owner caveat does not block the taxonomy.

This note is the evidence, not the register change. The register, `taxonomy.json`, tests and issues are changed by the implementation work.

## Recommendations

These are the evidence-based recommendations behind the decisions above, not legal advice. They do not change any register entry.

### NBN Atlas: re-source to UKSI

Do not set the NBN entry to `approved`. The confirmed decision is to remove NBN as a source and cite UKSI `taxonGroup_s` only.

- What is supported: `taxonGroup_s`, `habitat_s` and `habitat_m_s` are UKSI-derived, and UKSI is published under Creative Commons Attribution. That is the strongest basis for the taxon group labels used in `taxonomy.json`.
- What is not supported: a licence for NBN's own `speciesGroup` values, and an explicit statement that the UKSI licence governs labels as served by the NBN API rather than NBN's own database rights.
- If the repository were to keep NBN-served fields instead of re-sourcing, a human would need written confirmation from the NBN Trust on the applicable licence, its version and attribution, and any additional terms for AI or aggregation use.
- Do not use `speciesGroup` labels in new work unless NBN grants permission. NBN's commercial guidance treats aggregation and AI/LLM training as commercial uses, and no open licence for `speciesGroup` was found.
- Correct the provenance wording "NBN Atlas marine realm" to a real UKSI-derived habitat field. No taxonomy change is made by this note.

### JNCC: superseded by EUNIS

The confirmed decision is to remove the JNCC Marine reference when issue #29 replaces the Marine label with EUNIS.

- OGL 3.0 is evidenced only for the Resource Hub "Overview of changes" document.
- If the reference is kept instead, a human must obtain written confirmation from JNCC that the MHC v22.04 microsite classification content is licensed under OGL 3.0 or another open licence that permits database, software and AI use, with the required attribution.
- Until then, treat the microsite content as restricted. If JNCC confirms OGL 3.0, the standard attribution in its Open Data Policy is "Contains Joint Nature Conservation Committee data © copyright and database right 2018" (J5), with the year and any third-party attribution to be confirmed.
- Citation for the classification remains "JNCC (2022) The Marine Habitat Classification for Britain and Ireland Version 22.04. [Date accessed]. Available from: https://mhc.jncc.gov.uk/".

### EUNIS: approved for level 1 and level 2 references

- The core EEA-owned tabular data is labelled CC-BY 4.0 with the EEA as copyright holder.
- The repository uses only EUNIS level 1 and level 2 codes and names from those tables. It does not use the crosswalk columns.
- WEnR is credited as the compiling organisation, and the crosswalk columns carry third-party typologies. If future work uses those columns, confirm their rights first; that is outside the current scope.
- The attribution to use is "© European Environment Agency (EEA), EUNIS habitat classification, CC BY 4.0" with a link to the licence and the Datahub source.
