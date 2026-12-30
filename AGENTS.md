# AgriPlan AI repository instructions

- Use the existing FastAPI, React/TypeScript, SQLite and ML modules.
- Keep synthetic data visibly identified; never merge synthetic and observed market series or report synthetic metrics as actual market performance.
- Preserve price and yield units (INR/quintal, quintals/acre), validate inputs and keep financial assumptions editable.
- Run `python -m pytest -q`, `npm run build` in `frontend` and relevant browser tests before reporting completion.
- Update PROJECT_STATUS.md with verified results and limitations when changing major functionality.
- Never commit API keys. Keep attribution and provenance in `data/sources.json` and DATA_SOURCES.md.
