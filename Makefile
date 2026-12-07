.PHONY: all build lint lint-check format typecheck qa check publish publish-test \
		clean demo showcase todo test test-window test-asan memory-test performance-test

all: build

# Without build isolation the build dir stays valid, so only changed files recompile.
BUILD_DEPS = uv sync --no-install-project
REBUILD = uv sync --no-build-isolation-package microui-py --reinstall-package microui-py

build:
	@$(BUILD_DEPS) && $(REBUILD)

LINT_PATHS = src/ tests/ examples/ scripts/

lint:
	@uv run ruff check --fix $(LINT_PATHS)

lint-check:
	@uv run ruff check $(LINT_PATHS)

format:
	@uv run ruff format src/

typecheck:
	@uv run mypy src/

# Non-mutating; CI runs this.
qa: lint-check typecheck test

check:
	@uv run twine check dist/*

publish-test:
	@uv run twine upload -r testpypi dist/*

publish:
	@uv run twine upload dist/*

clean:
	@rm -rf build
	@find . -type d -name __pycache__ -exec rm -rf {} \; -prune
	@find . -type d -path ".*_cache"  -exec rm -rf {} \; -prune

demo:
	@uv run python examples/demo.py

showcase:
	@uv run python examples/showcase.py

todo:
	@uv run python examples/todo.py

test: build
	@uv run pytest

test-window: build
	@PYMUI_WINDOW_TESTS=1 uv run pytest

# Build with AddressSanitizer in its own build dir, run the tests, then rebuild
# normally. macOS only: the ASan runtime must be preloaded into Python.
# Homebrew's SDL2 is sdl2-compat, which dlopens SDL3 via @loader_path; under the
# ASan dlopen interceptor that resolves elsewhere, so give a fallback path.
ASAN_LIB = $(shell clang -print-file-name=libclang_rt.asan_osx_dynamic.dylib)
ASAN_LIBPATH = $(shell brew --prefix 2>/dev/null)/lib:/usr/local/lib:/usr/lib
test-asan:
	@$(BUILD_DEPS) && SKBUILD_BUILD_DIR="build/asan-{wheel_tag}" \
		CMAKE_ARGS="-DCMAKE_C_FLAGS=-fsanitize=address\ -fno-omit-frame-pointer -DCMAKE_MODULE_LINKER_FLAGS=-fsanitize=address -DCMAKE_BUILD_TYPE=RelWithDebInfo" \
		$(REBUILD)
	@DYLD_INSERT_LIBRARIES=$(ASAN_LIB) DYLD_FALLBACK_LIBRARY_PATH=$(ASAN_LIBPATH) \
		ASAN_OPTIONS=detect_stack_use_after_return=1 \
		.venv/bin/python -m pytest -q -p no:cacheprovider; \
		s=$$?; $(REBUILD); test $$s -eq 0

memory-test:
	@echo "Running memory leak detection..."
	@uv run python scripts/memory_leak_test.py --verbose

performance-test:
	@echo "Running performance benchmarks..."
	@uv run python scripts/benchmark.py
