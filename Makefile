SHELL := /bin/bash

.PHONY: test api-test chain-test

test: api-test chain-test

api-test:
	pytest api/tests

chain-test:
	cd blockchain && npx hardhat test
