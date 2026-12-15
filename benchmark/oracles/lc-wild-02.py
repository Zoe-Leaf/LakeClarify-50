"""Oracle for lc-wild-02 (from wildfire-easy-2): GACC abbreviation intersecting the most US states."""
import json
import warnings
from pathlib import Path
import geopandas as gpd

warnings.filterwarnings("ignore")


def main() -> None:
    gdf_usa = gpd.read_file(Path("data/usa.gpkg"))
    gdf_nifc = gpd.read_file(Path("data/nifc_geographic_areas.gpkg")).to_crs(gdf_usa.crs)
    gdf_usa_dissolved = gdf_usa.dissolve(by="adm1_name", as_index=False)
    joined = gpd.sjoin(gdf_usa_dissolved, gdf_nifc, how="right", predicate="intersects")
    counts = joined.groupby("GACCAbbreviation")["adm1_name"].nunique()
    top_abbr = str(counts.idxmax())
    print(json.dumps(top_abbr, ensure_ascii=False))


if __name__ == "__main__":
    main()
