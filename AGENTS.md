# FPV Course Kit
- For a reconstruction, use the repository skill `$reconstruct-fpv-course` in `.agents/skills/reconstruct-fpv-course/SKILL.md`. If skill discovery is unavailable, read it directly. Respond in the operator's language.
- Keep original footage, poses, surveys, venue-specific code and exports under ignored `private/` or outside this repository. Use a new output directory for each run. Do not put personal session data or commercial game assets in fixtures.
- Coordinates are XYZ, Y up, metres after alignment. Keep observed geometry, timing planes, start, path and decoration distinct. A course diagram is a hypothesis. Preserve evidence and uncertainties.
- This project generates local files only. Do not edit simulator profiles, distribute third-party binaries, publish, or send recordings to external services as part of a build.
- When changing code, run `python -m unittest discover -s tests -v` from the repository root. Keep demo data synthetic. For coordinate or format changes, test a rotated, asymmetric layout, reversed travel and vertically stacked crossings. Update docs/format.md and the sample together.
