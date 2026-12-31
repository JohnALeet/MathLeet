# MathLeet. Type `make` to start, or `make help` for everything else.
COMMANDS := desk check legal explain show connect reps mixed find-mistake teach-back flashcards problem practice myweek study stuck weekly-test exam duck

.PHONY: app run build test home help clean helper it senior orchestrator $(COMMANDS)

run: build
	@app/run.sh

# make check, make reps and so on start with that command.
$(COMMANDS): build
	@app/run.sh "/$@"

build: bin/deskshot bin/Listen.app/Contents/MacOS/Listen bin/Facet.app/Contents/MacOS/Facet bin/cardpress

bin/deskshot: $(wildcard camera/*.swift) camera/Info.plist
	@mkdir -p bin
	@echo "Building the camera tool..."
	@swiftc -O camera/*.swift -o $@ -Xlinker -sectcreate -Xlinker __TEXT -Xlinker __info_plist -Xlinker camera/Info.plist

bin/Listen.app/Contents/MacOS/Listen: listen/main.swift listen/Info.plist
	@mkdir -p $(@D)
	@echo "Building the listener..."
	@cp listen/Info.plist bin/Listen.app/Contents/Info.plist
	@swiftc -O listen/main.swift -o $@
	@codesign --force --sign - bin/Listen.app 2>/dev/null

bin/Facet.app/Contents/MacOS/Facet: $(wildcard facet/window/*.swift) facet/window/Info.plist
	@mkdir -p $(@D)
	@echo "Building the Facet window..."
	@cp facet/window/Info.plist bin/Facet.app/Contents/Info.plist
	@swiftc -O facet/window/*.swift -o $@
	@codesign --force --sign - bin/Facet.app 2>/dev/null

bin/cardpress: cards/press.swift
	@mkdir -p bin
	@echo "Building the card printer..."
	@swiftc -O cards/press.swift -o $@

# MathLeet in the Dock and in Spotlight. APPS=FOLDER puts it somewhere else.
APPS ?= $(HOME)/Applications
app: build
	@launcher/install.sh "$(APPS)"

# A second Claude that works on the app in its own copy of the code.
NAME ?= helper
helper:
	@app/helper.sh "$(NAME)"

# The chain of agents. Each one is a fork of the one before it: see docs/roles/README.md
it senior orchestrator:
	@app/org.sh $@

test: build
	@python3 tests/test.py

home:
	@python3 app/server.py --open home 2>/dev/null || python3 app/server.py --home

help:
	@echo "make            start MathLeet: home page, coach and desk camera"
	@echo "make home       open only the home page"
	@echo "make test       run the tests"
	@echo "make helper     start a second Claude that works on the app, in its own copy"
	@echo "make it, make senior, make orchestrator     the chain of agents, each a fork of the one before"
	@echo "make clean      remove built programs (your data is kept)"
	@echo "Start with a command: $(COMMANDS:%=make %)" | fold -s -w 78

clean:
	rm -rf bin
