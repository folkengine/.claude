"""Write the public tide feed that partner sites read."""
import json


def row(station, height_mm):
    return {"station_id": station, "height_mm": height_mm}


def export(rows, out):
    json.dump([row(*r) for r in rows], out)
