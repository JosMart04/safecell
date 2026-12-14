# Source from the repository root: . tools/esp32/idf-env.sh
# Uses a private ESP-IDF v5.5.2 checkout and tools under SC_IDF_BASE (default build/h4).
# See docs/controller.md for the pinned framework commit and submodules.
base="$(cd "${SC_IDF_BASE:-build/h4}" && pwd)"
export IDF_TOOLS_PATH="$base/tools" IDF_PATH="$base/idf" IDF_SKIP_CHECK_SUBMODULES=1 IDF_COMPONENT_MANAGER=0
export IDF_PYTHON_ENV_PATH="$(echo "$base"/tools/python_env/*)"
export PATH="$IDF_PYTHON_ENV_PATH/bin:$base/cmtools/bin:$(echo "$base"/tools/tools/xtensa-esp-elf/*/xtensa-esp-elf/bin):$IDF_PATH/tools:$PATH"
export CMAKE_BUILD_PARALLEL_LEVEL=2
command -v idf.py >/dev/null && command -v xtensa-esp32-elf-gcc >/dev/null || echo "ESP-IDF not found under $base" >&2
