"""Step 1: parse raw inputs into canonical Documents; quarantine failures."""

from amie.step1_ingestion.ingest import ingest_file
from amie.step1_ingestion.parsers import PARSERS, ParseError

__all__ = ["PARSERS", "ParseError", "ingest_file"]
