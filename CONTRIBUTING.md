# Contributing to Pokémon Horizon

Please follow our [code of conduct](CODE_OF_CONDUCT.md). Report vulnerabilities
through the [security policy](SECURITY.md) so sensitive details stay private.

## Testing Public Pre-Releases

Check the [player guide](docs/player-guide.md) and search [open issues](https://github.com/Auda29/pokemon-horizon-world-champion/issues)
before [reporting a bug](https://github.com/Auda29/pokemon-horizon-world-champion/issues/new?template=bug_report.yml).
Include the release, device, operating system, browser or emulator and core,
starting region, current location and badge count. Give the shortest steps
that reproduce the problem, what you expected and what happened. Copy any
error text after removing private details. Mention if you migrated a save.

**Keep ROMs and personal saves private.** Never attach them to a report.

## Development

Use Python 3.12 and Node.js 22. In a Python virtual environment on Linux x86-64
with glibc, install the same hash-checked Pillow wheel as CI and run these
checks from the repository root.

```sh
python3 -m pip install --only-binary=:all: --require-hashes -r config/ci-requirements.txt
make check
make patcher-check
```

On other platforms install Pillow 11.1.0 for your Python environment.
The first command after installation checks documentation, project pins and
the full test suite. The second runs the focused patcher tests. Neither
requires retail ROMs.

Keep pull requests focused and include tests for changed behavior. Describe
the checks you ran. Use synthetic fixtures only. Never commit ROMs, saves,
third-party assets, extracted game data, generated patches or local paths.
