BINDIR ?= $(HOME)/.local/bin

.PHONY: install

# Link dvm into BINDIR, so a pull of this repository updates the command.
install:
	mkdir -p "$(BINDIR)"
	ln -sf "$(CURDIR)/dvm" "$(BINDIR)/dvm"
