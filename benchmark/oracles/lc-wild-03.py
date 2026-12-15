"""Oracle for lc-wild-03 (from wildfire-easy-3): US states intersecting the most NIFC Geographic Areas."""
import json
import warnings
from pathlib import Path
import geopandas as gpd

warnings.filterwarnings("ignore")


def main() -> None:
    gdf_usa = gpd.read_file(Path("data/usa.gpkg"))
    gdf_nifc = gpd.read_file(Path("data/nifc_geographic_areas.gpkg")).to_crs(gdf_usa.crs)
    gdf_usa_dissolved = gdf_usa.dissolve(by="adm1_name", as_index=False)
    joined = gpd.sjoin(gdf_usa_dissolved, gdf_nifc, how="left", predicate="intersects")
    counts = joined.groupby("adm1_name")["GACCAbbreviation"].nunique()
    max_n = counts.max()
    top_states = sorted(counts[counts == max_n].index.astype(str).tolist())
    print(json.dumps(top_states, ensure_ascii=False))


if __name__ == "__main__":
    main()
