.PHONY: test clean fmt publish db-reset newsletter

test:
	cargo test

fmt:
	cargo fmt

clean:
	rm -rf target

publish:
	cargo publish --registry tidepool-internal

db-reset:
	./scripts/db_reset.sh

newsletter:
	python3 scripts/newsletter.py
