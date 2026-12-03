# Data sources

Dataset: ERA5-Land hourly data from the Copernicus Climate Data Store (https://cds.climate.copernicus.eu/). The default variables are volumetric soil water layers 1 and 2. The validator recognizes their common NetCDF short names swvl1 and swvl2. Other configured variables must match their returned names unless aliases are added.

Check current request schema, dataset terms, credentials and attribution requirements before live downloads or redistribution. The tests generate synthetic NetCDF files and do not access the external service.
