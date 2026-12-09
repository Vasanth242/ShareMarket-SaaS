"""Read-only ST Daily Touch integration adapter.

Standalone process. Never imports the ST application, never touches Django, never
calls a broker, never writes ST runtime state. It reads a narrow allowlist of ST
state files and publishes atomic, hashed, sequence-numbered snapshots for
ShareMarket to ingest.
"""

__version__ = "1.0.0"
