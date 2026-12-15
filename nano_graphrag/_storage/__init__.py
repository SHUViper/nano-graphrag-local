from .gdb_networkx import NetworkXStorage
from .gdb_neo4j import Neo4jStorage
from .vdb_nanovectordb import NanoVectorDBStorage
from .kv_json import JsonKVStorage


def __getattr__(name):
    if name == "HNSWVectorStorage":
        from .vdb_hnswlib import HNSWVectorStorage
        return HNSWVectorStorage
    raise AttributeError(name)
