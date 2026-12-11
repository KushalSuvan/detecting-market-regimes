# Data contracts
What each layer promises to the next. A schema change means a new version, never an edit.
- **Envelope v1** (ingestor → landing): defined in [spec 001 §6](../specs/001-ingestor/spec.md), and enforced in Spark by `ENVELOPE_SCHEMA` in `lakehouse/bronze/landing_to_bronze.py`.
