# Docs accuracy pass
2026-12-12 · Andrew Wang · andrewwang/docs-accuracy · PR #TBD

**Changed:** docs only, no code.
- `README.md`: intro says LCSC part numbers where verified, prices/stock via the LCSC
  Open API when a key is set. Status rewritten: Builder retries on Reviewer errors;
  the Builder can wire I2C/SPI/UART/OneWire (no SPI/UART module in the library yet;
  DS18B20 is OneWire); the alarm uses `Spec.threshold`, else calibration mode; LCSC lookup
  needs `LCSC_API_KEY`/`LCSC_API_SECRET`; the library has 11 modules.
- `docs/submission.md`: same price wording; the Concierge handles designs concurrently
  (`handle_messages_concurrently=True`), not one at a time; the humidity demo and the
  Questioner both note they need `ASI1_API_KEY`.
- `docs/spec.md`: I2C clash check is the Reviewer's (`reviewer/checks.py`), not the
  Ideator's; the humidity demo prompt needs `ASI1_API_KEY`.
- `.env.example`: added optional `LCSC_API_KEY`/`LCSC_API_SECRET`; the ASI1 comment covers
  both the Questioner and the Ideator (demo data without a key).
- `deploy/README.md`: prod `.env` needs `CONCIERGE_MODE=agents` and `CONCIERGE_SEED` (or
  `CONCIERGE_ADDRESS`) visible to every agent; `<TEAM>_ADDRESS` optional; mailbox
  connect is for the Concierge only; firewall ports 8002-8005 under `--network host`.
- `fixtures/plant_alarm/spec.json`: requirement now "Beep while the soil is too dry"
  (the sketch alarms when the raw reading is above the threshold; no test asserted the
  old text).

**Broken / known issues:** none new. The Dockerfile is still not built and verified.
**Next:** whoever owns `deploy/CHECKLIST.md` adds its link to `deploy/README.md`.
