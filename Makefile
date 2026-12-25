# Spend It Right — Shortcut Makefile (for macOS/Linux/Git Bash/WSL)
# On Windows PowerShell without `make`, run the equivalent command shown in README.md.

.PHONY: test validate-sample install

test:
	python -m unittest discover -s tests -v

validate-sample:
	python data/validate_youniverse_sample.py --max-video-mb 20

install:
	pip install -r requirements.txt
