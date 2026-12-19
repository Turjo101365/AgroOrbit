"""Training only. Builds district-month weather for the long-history yield experiment (step 1b).

Rain: CHIRPS v3.0 monthly (one version for every year), read straight from the Climate Hazards Center's public
cloud-optimised GeoTIFFs. Bangladesh sits inside one 512x512 tile, so each month is one HTTP range request.
Temperature: NASA POWER monthly T2M at each district's centroid. POWER rain is never used (it jumps in 2016).
Districts: geoBoundaries BGD ADM2 (CC BY 4.0). None of these needs an account.

    python -m app.ml.fetch_weather            # writes data/raw/weather/*.csv (gitignored)
"""
import csv
import json
import struct
import time
import urllib.request
from pathlib import Path

import numpy as np

from app.config import ROOT

OUT = ROOT / "data" / "raw" / "weather"
COG = "https://data.chc.ucsb.edu/products/CHIRPS/v3.0/monthly/global/cogs/chirps-v3.0.{y}.{m:02d}.cog"
BOUNDS = "https://github.com/wmgeolab/geoBoundaries/raw/main/releaseData/gbOpen/BGD/ADM2/geoBoundaries-BGD-ADM2_simplified.geojson"
POWER = ("https://power.larc.nasa.gov/api/temporal/monthly/point?parameters=T2M,T2M_MAX&community=AG"
         "&longitude={lon:.4f}&latitude={lat:.4f}&start={a}&end={b}&format=JSON")
FIRST_YEAR, LAST_YEAR = 2003, 2025
UA = {"User-Agent": "agroorbit-training/1.0"}


def get(url: str, rng: tuple[int, int] | None = None, tries: int = 4) -> bytes:
    headers = dict(UA)
    if rng:
        headers["Range"] = f"bytes={rng[0]}-{rng[1]}"
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=120) as r:
                return r.read()
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(2 * (i + 1))


# --- TIFF ---------------------------------------------------------------------------------------

def lzw_decode(data: bytes) -> bytes:
    """TIFF LZW (MSB-first codes, early change)."""
    out, table, prev = bytearray(), [], None
    width, pos, nbits = 9, 0, len(data) * 8
    padded = data + b"\x00\x00\x00"
    while pos + width <= nbits:
        i = pos >> 3
        code = ((padded[i] << 16 | padded[i + 1] << 8 | padded[i + 2]) >> (24 - (pos & 7) - width)) & ((1 << width) - 1)
        pos += width
        if code == 256:
            table, width, prev = [bytes([k]) for k in range(256)] + [b"", b""], 9, None
            continue
        if code == 257:
            break
        if prev is None:
            entry = table[code]
        else:
            entry = table[code] if code < len(table) else prev + prev[:1]
            table.append(prev + entry[:1])
        out += entry
        prev = entry
        if len(table) + 1 >= (1 << width) and width < 12:
            width += 1
    return bytes(out)


def read_ifd(head: bytes) -> dict:
    bo = "<" if head[:2] == b"II" else ">"
    off = struct.unpack(bo + "I", head[4:8])[0]
    fmt = {3: ("H", 2), 4: ("I", 4), 12: ("d", 8), 16: ("Q", 8)}
    tags = {}
    for i in range(struct.unpack(bo + "H", head[off:off + 2])[0]):
        tag, typ, cnt = struct.unpack(bo + "HHI", head[off + 2 + 12 * i: off + 10 + 12 * i])
        if typ not in fmt:
            continue
        f, size = fmt[typ]
        raw = head[off + 10 + 12 * i: off + 14 + 12 * i]
        if cnt * size > 4:
            p = struct.unpack(bo + "I", raw)[0]
            raw = head[p: p + cnt * size]
        tags[tag] = struct.unpack(bo + f * cnt, raw[: cnt * size])
    tags["bo"] = bo
    return tags


class ChirpsTile:
    """The one CHIRPS tile that covers Bangladesh, with its grid."""

    def __init__(self, url: str):
        t = read_ifd(get(url, (0, 65535)))
        assert t[259] == (5,) and t[339] == (3,) and t[258] == (32,), "expected LZW float32"
        assert t.get(317, (1,)) == (1,), "predictor not supported"
        self.res = t[33550][0]
        self.lon0, self.lat0 = t[33922][3], t[33922][4]
        tw, th, width = t[322][0], t[323][0], t[256][0]
        col, row = int((88.0 - self.lon0) / self.res) // tw, int((self.lat0 - 26.7) / self.res) // th
        if int((92.7 - self.lon0) / self.res) // tw != col or int((self.lat0 - 20.5) / self.res) // th != row:
            raise RuntimeError("Bangladesh spans more than one tile; reader needs updating")
        k = row * ((width + tw - 1) // tw) + col
        off, n = t[324][k], t[325][k]
        raw = lzw_decode(get(url, (off, off + n - 1)))
        assert len(raw) == tw * th * 4, f"tile decoded to {len(raw)} bytes"
        self.grid = np.frombuffer(raw, dtype=t["bo"] + "f4").reshape(th, tw)
        self.x0 = self.lon0 + col * tw * self.res  # west edge of the tile
        self.y0 = self.lat0 - row * th * self.res  # north edge of the tile


# --- districts ----------------------------------------------------------------------------------

def in_ring(x: np.ndarray, y: np.ndarray, ring) -> np.ndarray:
    """Even-odd point-in-polygon for one ring of (lon, lat) points."""
    r = np.asarray(ring, float)
    inside = np.zeros(np.shape(x), bool)
    for a, b, c, d in zip(r[:, 0], r[:, 1], np.roll(r[:, 0], 1), np.roll(r[:, 1], 1)):
        inside ^= ((b > y) != (d > y)) & (x < (c - a) * (y - b) / np.where(d == b, 1e-12, d - b) + a)
    return inside


def cell_grid(tile: ChirpsTile):
    h, w = tile.grid.shape
    lon = tile.x0 + (np.arange(w) + 0.5) * tile.res
    lat = tile.y0 - (np.arange(h) + 0.5) * tile.res
    return np.meshgrid(lon, lat)


def district_masks(tile: ChirpsTile) -> dict[str, np.ndarray]:
    X, Y = cell_grid(tile)
    masks = {}
    for f in json.loads(get(BOUNDS))["features"]:
        g = f["geometry"]
        m = np.zeros(X.shape, bool)
        for poly in (g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]):
            outer = np.asarray(poly[0])
            box = (X >= outer[:, 0].min()) & (X <= outer[:, 0].max()) & (Y >= outer[:, 1].min()) & (Y <= outer[:, 1].max())
            part = in_ring(X[box], Y[box], poly[0])
            for hole in poly[1:]:
                part &= ~in_ring(X[box], Y[box], hole)
            m[box] |= part
        masks[f["properties"]["shapeName"]] = m
    return masks


# --- main ---------------------------------------------------------------------------------------

def fetch_chirps() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "chirps_v3_district_month.csv"
    done = {(r["year"], r["month"]) for r in csv.DictReader(open(path, newline=""))} if path.exists() else set()
    masks = None
    with open(path, "a", newline="") as fh:
        w = csv.writer(fh)
        if not done:
            w.writerow(["district", "year", "month", "rain_mm", "cells", "source"])
        for y in range(FIRST_YEAR, LAST_YEAR + 1):
            for mth in range(1, 13):
                if (str(y), str(mth)) in done:
                    continue
                tile = ChirpsTile(COG.format(y=y, m=mth))
                masks = masks or district_masks(tile)
                for name, m in sorted(masks.items()):
                    v = tile.grid[m]
                    v = v[v > -9000]
                    w.writerow([name, y, mth, round(float(v.mean()), 2) if v.size else "", int(v.size), "CHIRPS v3.0 monthly"])
                fh.flush()
                print("chirps", y, mth, flush=True)
    return path


def fetch_power() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    tile = ChirpsTile(COG.format(y=2015, m=1))
    X, Y = cell_grid(tile)
    path = OUT / "power_t2m_district_month.csv"
    with open(path, "w", newline="") as fh:
        wr = csv.writer(fh)
        wr.writerow(["district", "year", "month", "t2m_c", "t2m_max_c", "lon", "lat", "source"])
        for name, m in sorted(district_masks(tile).items()):
            cx, cy = float(X[m].mean()), float(Y[m].mean())
            p = json.loads(get(POWER.format(lon=cx, lat=cy, a=FIRST_YEAR, b=LAST_YEAR)))["properties"]["parameter"]
            for key, t in sorted(p["T2M"].items()):
                if key[4:] == "13" or t is None or t < -900:
                    continue
                tm = p["T2M_MAX"].get(key)
                wr.writerow([name, int(key[:4]), int(key[4:]), t, tm if tm is not None and tm > -900 else "",
                             round(cx, 4), round(cy, 4), "NASA POWER monthly T2M (MERRA-2)"])
            print("power", name, flush=True)
    return path


if __name__ == "__main__":
    print(fetch_power())
    print(fetch_chirps())
