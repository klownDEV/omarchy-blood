SHELL := /bin/bash
VERSION := $(shell sed -n 's/^ *version: "\(.*\)"/\1/p' package.blood)
NAME := omarchy-blood-$(VERSION)
ARCH := $(shell uname -m)
TARBALL := $(NAME)-linux-$(ARCH).tar.gz
STUDIO_TARBALL := $(NAME)-studio-linux-$(ARCH).tar.gz
NOTICE_FILES := licenses/Blood.txt licenses/Omarchy.txt licenses/UNICODE-LICENSE.txt licenses/THIRD-PARTY-NOTICES.md
SYSTEM_FILES := widgets/system/manifest.json widgets/system/Activity.js widgets/system/Activity.qml
DOC_FILES := README.md docs/USAGE.md docs/TESTING.md docs/blood.webp docs/pulse.svg \
             docs/studio.png docs/doctor.png docs/shortcuts.png docs/commands.png docs/themes.png docs/battery.png docs/displays.png \
             docs/widgets.png docs/blood-moon/colors.toml
PORTABLE_FILES := omarchy-blood install install-widget manifest.json Watts.js Watts.qml LICENSE $(DOC_FILES) $(NOTICE_FILES) $(SYSTEM_FILES)
STUDIO_FILES := omarchy-blood-studio omarchy-blood-studio.desktop omarchy-blood-studio.svg studio-qt.txt
QT_SERIES = $(shell qmake6 -query QT_VERSION | cut -d. -f1,2)
export BLOOD_CPU := generic
# Strip local source modification times from the compiled Qt resources.
export QT_RCC_SOURCE_DATE_OVERRIDE := 1

# Optional machine-local tools stay outside source control and release archives.
ifneq ($(wildcard build/tools/blood/blood),)
export PATH := $(CURDIR)/build/tools/blood:$(CURDIR)/build/tools/bin:$(PATH)
export LD_LIBRARY_PATH := $(CURDIR)/build/tools/lib$(if $(LD_LIBRARY_PATH),:$(LD_LIBRARY_PATH))
endif

.PHONY: build test desktop-test package portable bench bench-system bench-commands privacy studio studio-test studio-portable studio-package release-test prepare-release
build:
	mkdir -p build
	blood build -o build/omarchy-blood

test: build
	blood check
	blood lint
	blood test
	python3 tests/cli.py
	python3 tests/commands.py
	python3 tests/doctor.py
	python3 tests/shortcuts.py
	python3 tests/system.py
	python3 tests/studio_i18n.py
	python3 tests/themes.py
	python3 tests/monitors.py
	python3 tests/privacy.py
	python3 tests/release.py
	python3 tests/setup.py
	python3 tests/docs.py
	node tests/widget.cjs
	test "$$(build/omarchy-blood --version)" = "omarchy-blood $(VERSION)"
	node -e 'for (const path of ["./manifest.json", "./widgets/system/manifest.json"]) if (require(path).version !== "$(VERSION)") process.exit(1)'
	bash -n install-widget
	bash tests/install.sh

desktop-test: test
	omarchy-plugin-validate .
	omarchy-plugin-validate widgets/system
	bash tests/shell.sh
	python3 tests/system_desktop.py
	python3 tests/commands_desktop.py
	python3 tests/compare.py
	python3 tests/themes_desktop.py

privacy:
	python3 tools/privacy.py

studio: build
	mkdir -p build/qt
	cd build/qt && qmake6 ../../studio/studio.pro && $(MAKE) -j2
	install -m755 build/qt/omarchy-blood-studio build/omarchy-blood-studio

studio-test: studio
	mkdir -p build/studio-test
	cd build/studio-test && qmake6 ../../studio/studio.pro CONFIG+=studio_test && $(MAKE) -j2
	bash tests/studio.sh

bench: build
	python3 tests/benchmark.py

bench-commands: build
	python3 tests/commands_desktop.py --benchmark

bench-system: build
	python3 tests/system_desktop.py --benchmark

portable: test
	mkdir -p dist build/$(NAME)/licenses build/$(NAME)/widgets/system build/$(NAME)/docs
	install -m755 build/omarchy-blood install install-widget build/$(NAME)/
	install -m644 LICENSE manifest.json Watts.qml Watts.js build/$(NAME)/
	for file in $(DOC_FILES); do install -Dm644 "$$file" "build/$(NAME)/$$file" || exit 1; done
	install -m644 $(NOTICE_FILES) build/$(NAME)/licenses/
	install -m644 $(SYSTEM_FILES) build/$(NAME)/widgets/system/
	tar --sort=name --owner=0 --group=0 --numeric-owner --mtime=@0 -C build -czf dist/$(TARBALL) $(addprefix $(NAME)/,$(PORTABLE_FILES))
	cd dist && sha256sum $(TARBALL) > $(TARBALL).sha256
	python3 tools/check_archive.py dist/$(TARBALL)

studio-portable: portable studio-test
	printf '%s\n' "$(QT_SERIES)" > build/studio-qt.txt
	install -m644 build/studio-qt.txt build/$(NAME)/
	install -m755 build/omarchy-blood-studio build/$(NAME)/
	install -m644 studio/omarchy-blood-studio.desktop build/$(NAME)/
	install -m644 studio/studio.svg build/$(NAME)/omarchy-blood-studio.svg
	tar --sort=name --owner=0 --group=0 --numeric-owner --mtime=@0 -C build -czf dist/$(STUDIO_TARBALL) $(addprefix $(NAME)/,$(PORTABLE_FILES) $(STUDIO_FILES))
	cd dist && sha256sum $(STUDIO_TARBALL) > $(STUDIO_TARBALL).sha256
	python3 tools/check_archive.py --studio dist/$(STUDIO_TARBALL)

release-test: studio-portable
	python3 tests/portable.py dist/$(TARBALL) dist/$(STUDIO_TARBALL)

prepare-release:
	python3 tools/prepare_release.py

package: portable
	test "$(ARCH)" = x86_64
	mkdir -p build/arch build/local-packages
	cp dist/$(TARBALL) build/arch/
	sed -e 's/@VERSION@/$(VERSION)/g' -e "s/@SHA256@/$$(cut -d' ' -f1 dist/$(TARBALL).sha256)/g" packaging/PKGBUILD.in > build/arch/PKGBUILD
	cd build/arch && PKGDEST="$(CURDIR)/build/local-packages" makepkg --force --clean --noconfirm
	cd build/local-packages && sha256sum $(NAME)-1-$(ARCH).pkg.tar.zst > $(NAME)-1-$(ARCH).pkg.tar.zst.sha256

studio-package: package studio-portable
	mkdir -p build/arch-studio
	cp dist/$(STUDIO_TARBALL) build/arch-studio/
	sed -e 's/@VERSION@/$(VERSION)/g' -e "s/@SHA256@/$$(cut -d' ' -f1 dist/$(STUDIO_TARBALL).sha256)/g" packaging/studio.PKGBUILD.in > build/arch-studio/PKGBUILD
	sed -i 's/@QT_SERIES@/$(QT_SERIES)/g' build/arch-studio/PKGBUILD
	cd build/arch-studio && PKGDEST="$(CURDIR)/build/local-packages" makepkg --force --clean --noconfirm
	cd build/local-packages && sha256sum omarchy-blood-studio-$(VERSION)-1-$(ARCH).pkg.tar.zst > omarchy-blood-studio-$(VERSION)-1-$(ARCH).pkg.tar.zst.sha256
