# Contributing to AlphaDiff

Start with a decision a builder struggled to make. For example, two public
issues may sound urgent even though a newer release already addresses them.
Share the smallest example that shows the problem, the result you got and the
decision you expected. Remove credentials, private repository names and paths.
Please do not upload a working directory or a complete private snapshot.

## Local checks

Run these from the checkout with Python 3.10 or newer. No credentials or network are required.

```sh
python -m unittest discover -s tests -v
python scripts/build_report.py --demo --strict --open
```

- Keep the runtime standard-library only. Mock HTTP requests in tests.
- For collector changes, cover both forge response formats and the failure path.
- For a new report field, update [the format guide](docs/report.md). Keep reports without `focus` readable.
- Edit `templates/report_app.html` and the example JSON files. Regenerate the checked-in demo with `python scripts/build_report.py --demo --strict --out examples/sample-report.html` before running the tests.
- Check both languages, narrow screens, theme switching, the copied experiment, and print preview. Refresh the screenshots in `assets/` if the first screen changes.

Keep the PR focused on one user-visible decision or failure. Include the checks
you ran and call out any provider behavior you couldn't verify.
