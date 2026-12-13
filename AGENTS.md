# AGENTS.md

Cursor development rules for anomaly-agent.

- Python 3.11+, managed with Poetry.
- Keep code in `anomaly_agent/`; one subsystem per subfolder.
- Never commit `.env`; add new variables to `.env.example`.
- Add tests under `tests/`.
