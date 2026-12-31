.PHONY: check release release-repro release-check patcher-check

PYTHON ?= python3

check:
	$(PYTHON) tools/gba_check.py
	$(PYTHON) -m unittest discover -s tests -v

patcher-check:
	python3 -B -S -m unittest -v tests.test_gba_m7_multirom_patcher \
		tests.test_gba_release_site.WebPatcherNodeTests.test_analytics_pageviews_and_fixed_patcher_events \
		tests.test_gba_release_site.WebPatcherNodeTests.test_language_switch_confirms_before_losing_files_or_diagnostics

release:
	python3 tools/gba_release.py build

release-repro:
	python3 tools/gba_release.py build --verify-reproducible

release-check:
	python3 -B -S tools/gba_release.py verify-manifest
