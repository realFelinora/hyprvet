PREFIX ?= /usr
LIBDIR = $(PREFIX)/lib/hyprvet

install:
	install -d $(DESTDIR)$(LIBDIR)/hyprvet
	install -m644 hyprvet/*.py $(DESTDIR)$(LIBDIR)/hyprvet/
	install -d $(DESTDIR)$(PREFIX)/bin
	printf '#!/usr/bin/python3 -I\nimport sys\nsys.path.insert(0, "%s")\nfrom hyprvet.cli import main\nsys.exit(main())\n' "$(LIBDIR)" > $(DESTDIR)$(PREFIX)/bin/hyprvet
	chmod 755 $(DESTDIR)$(PREFIX)/bin/hyprvet
	install -Dm644 pacman/hyprvet.hook $(DESTDIR)$(PREFIX)/share/libalpm/hooks/hyprvet.hook

uninstall:
	rm -rf $(DESTDIR)$(LIBDIR)
	rm -f $(DESTDIR)$(PREFIX)/bin/hyprvet $(DESTDIR)$(PREFIX)/share/libalpm/hooks/hyprvet.hook

test:
	python -m unittest discover -s tests

.PHONY: install uninstall test
