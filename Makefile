.PHONY: check release release-repro release-check patcher-check

PYTHON ?= python3

check:
	$(PYTHON) tools/gba_check.py
	$(PYTHON) -m unittest discover -s tests -v

patcher-check:
	python3 -B -S -m unittest discover -s tests -p test_gba_m7_multirom_patcher.py -v

release:
	python3 tools/gba_release.py build

release-repro:
	python3 tools/gba_release.py build --verify-reproducible

release-check:
	python3 -B -S tools/gba_release.py verify-manifest
