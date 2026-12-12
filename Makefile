BINDIR ?= $(HOME)/.local/bin

.PHONY: install test

# Link dvm into BINDIR, so a pull of this repository updates the command.
install:
	mkdir -p "$(BINDIR)"
	ln -sf "$(CURDIR)/dvm" "$(BINDIR)/dvm"

# The tests run dvm and the hook against scratch repositories, with stand-ins for ssh and devvm.
test:
	python3 -m unittest discover -s tests
