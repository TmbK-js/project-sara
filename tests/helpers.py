import os
import random

from engine.dataset import Record, load_records
from engine.dynamic_array import DynamicArray

HERE = os.path.dirname(__file__)
SAMPLE = os.path.join(HERE, "fixtures", "sample.csv")
DIRTY = os.path.join(HERE, "fixtures", "dirty_official.txt")


def sample_records():
    return load_records(SAMPLE)[0]


def random_records(n, seed=0):
    rnd = random.Random(seed)
    words = ["san", "jose", "maria", "centro", "las", "flores", "lomas", "vista", "real", "norte"]
    out = DynamicArray()
    for i in range(n):
        cp = f"{rnd.randint(1000, 99999):05d}"
        name = " ".join(rnd.choice(words) for _ in range(rnd.randint(1, 3)))
        mun = rnd.choice(["Alfa", "Beta", "Gamma", "Delta"])
        out.append(Record(cp, name.title(), "Colonia", mun, rnd.choice(["Yucatán", "Campeche"]), row_id=i))
    return out
