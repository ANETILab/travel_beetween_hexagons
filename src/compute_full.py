import json
from multiprocessing import Pool

import geopandas as gpd
import polars as pl
import polars_h3 as plh3
from valhalla import Actor, get_config


def process_output(matrix_output: dict, query: dict) -> pl.DataFrame:
    records = []
    for j in matrix_output["sources_to_targets"]:
        for i in j:
            from_id = query["sources"][i["from_index"]]["id"]
            to_id = query["targets"][i["to_index"]]["id"]
            records.append([from_id, to_id, i["distance"], i["time"]])
    return pl.from_records(
        records,
        schema=["from_index", "to_index", "distance", "time"],
        orient="row",
    )


if __name__ == "__main__":
    RES = 9
    CITY = "budapest"
    POOL = 8

    hexagons = gpd.read_file(f"../data/h3/budapest/{RES}.geojson")

    hexagons = (
        pl.from_pandas(hexagons[["h3"]])
        .with_columns(
            plh3.cell_to_latlng(pl.col.h3).alias("latlng"),
        )
        .with_columns(
            pl.struct(
                id=pl.col("h3"),
                lat=pl.col("latlng").list.get(0).round(7),
                lon=pl.col("latlng").list.get(1).round(7),
            ).alias("latlng"),
        )
    )

    config = get_config(
        tile_extract=f"../data/valhalla/{CITY}/valhalla_tiles.tar",
        tile_dir=f"../data/valhalla/{CITY}/",
    )

    config["service_limits"]["pedestrian"]["max_matrix_location_pairs"] = (
        len(hexagons) * len(hexagons) * 2
    )

    config["service_limits"]["auto"]["max_matrix_location_pairs"] = (
        len(hexagons) * len(hexagons) * 2
    )
    actor = Actor(config)

    query_pedestrian = {
        "sources": hexagons["latlng"].to_list(),
        "targets": hexagons["latlng"].to_list(),
        "costing": "pedestrian",
    }

    try:
        with open(f"../output/times_pedestrian_{RES}.json", "r") as fp:
            times_pedestrian = json.dump(fp)
    except FileNotFoundError:
        times_pedestrian = actor.matrix(query_pedestrian)

        with open(f"../output/times_pedestrian_{RES}.json", "w") as fp:
            json.dump(times_pedestrian, fp, indent=1)
