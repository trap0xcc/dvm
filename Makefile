BINDIR ?= $(HOME)/.local/bin

.PHONY: install uninstall test

# Link dvm into BINDIR, so a pull of this repository updates the command.
install:
	mkdir -p "$(BINDIR)"
	ln -sf "$(CURDIR)/dvm" "$(BINDIR)/dvm"

# Remove that link, and only that link: a dvm in BINDIR that is a file, or a link to another
# checkout, is not ours to delete.
uninstall:
	@if [ "$$(readlink "$(BINDIR)/dvm")" = "$(CURDIR)/dvm" ]; then \
	    rm -- "$(BINDIR)/dvm" && echo "removed $(BINDIR)/dvm"; \
	else \
	    echo "$(BINDIR)/dvm is not a link to $(CURDIR)/dvm: left alone"; \
	fi

# The tests run dvm and the hook against scratch repositories, with stand-ins for ssh and devvm.
test:
	python3 -m unittest discover -s tests
