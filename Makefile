.PHONY: backend-test backend-lint extension-typecheck extension-test extension-build validate

backend-test:
	cd backend && pytest

backend-lint:
	cd backend && ruff check app tests

extension-typecheck:
	npm --workspace extension run typecheck

extension-test:
	npm --workspace extension run test

extension-build:
	npm run build:extension

validate: backend-test backend-lint extension-typecheck extension-test extension-build
