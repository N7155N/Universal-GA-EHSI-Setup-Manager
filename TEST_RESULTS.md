# v0.1.0 validation
- PASS 12 Python fixture tests: multi-root/Steam discovery; Native isolation; profile preservation; bridge duplicates; manifest hash mismatch; OpenAIP counts; corrupt/missing schema and active WAL; geography schema; Sonny raster paths; Hybrid no writes; explicit safe exports.
- PASS Python compileall, CLI --version, headless Native inventory and frozen instrument manifest verification (local release copy).
- PASS byte-snapshot checks for test fixture inputs before/after inventory.
- NOT RUN Windows GUI rendering/DPI, actual Windows drive discovery, real local databases, Windows executable build, clean machine or simulator runtime validation. Linux host has no graphical display.
- No external requests, credential access, downloads or simulator file writes performed.
