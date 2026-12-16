BINDIR ?= $(HOME)/.local/bin
SKILLDIR ?= $(HOME)/.claude/skills

.PHONY: install uninstall install-skill uninstall-skill test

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

# Link the workflow skill into SKILLDIR, for a coding agent on the VM.
install-skill:
	mkdir -p "$(SKILLDIR)"
	ln -sfn "$(CURDIR)/skills/dvm-workflow" "$(SKILLDIR)/dvm-workflow"

# Remove that link, and only that link.
uninstall-skill:
	@if [ "$$(readlink "$(SKILLDIR)/dvm-workflow")" = "$(CURDIR)/skills/dvm-workflow" ]; then \
	    rm -- "$(SKILLDIR)/dvm-workflow" && echo "removed $(SKILLDIR)/dvm-workflow"; \
	else \
	    echo "$(SKILLDIR)/dvm-workflow is not a link to $(CURDIR)/skills/dvm-workflow: left alone"; \
	fi

# The tests run dvm and the hook against scratch repositories, with stand-ins for ssh and devvm.
test:
	python3 -m unittest discover -s tests
