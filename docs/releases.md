# Public Preview ZIP

1. Merge the reviewed change into `main`. The **Preview ZIP** check builds a ZIP from the tracked tree and tests an extracted copy on each pull request.
2. Tag the chosen commit as `vMAJOR.MINOR.PATCH-preview.N` and push that tag. Use a new version for each release.
3. Wait for **Test** and **Preview ZIP** on the tag commit. Download the **preview-zip** Actions artifact and extract its outer wrapper. The file to attach is the inner `fpv-course-kit-vMAJOR.MINOR.PATCH-preview.N.zip`. Match its SHA-256 to the build log.
4. Publish a GitHub prerelease for that tag with the verified ZIP attached. Link to the README at that tag. The workflow has read-only repository permissions and leaves publication to the maintainer.
5. Download the published asset and verify the checksum again. Extract it into a new folder and run the checks below from the extracted project root with Python 3.11 or 3.12 and Node.js installed.

```sh
python -m pip install -r requirements-all.txt
python -m unittest discover -s tests -v
node tests/viewer.mjs examples/demo.html
python simulate.py examples/course.json --laps 3 --out build/simulation
```

Confirm `build/simulation/report.json` shows `synthetic` set to true, status `pass` and three laps. The archive must contain `simulate.py`, the shared skill under `.agents/` and the Claude Code entry point under `.claude/`. Check that it contains no local recordings, exports or private workspace files.
