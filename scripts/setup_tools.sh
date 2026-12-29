#!/usr/bin/env bash
# Download the Java tools used by this project into ./tools (ignored by git).
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p tools/download tools/reader

fetch() {
  local url="$1" out="$2"
  if [ ! -s "$out" ]; then
    echo "Downloading $(basename "$out")..."
    curl -fL --retry 3 -o "$out" "$url"
  fi
}

fetch "https://github.com/openstreetmap/osmosis/releases/download/0.49.2/osmosis-0.49.2.zip" \
      "tools/download/osmosis-0.49.2.zip"
if [ ! -d tools/osmosis-0.49.2 ]; then
  unzip -q -o tools/download/osmosis-0.49.2.zip -d tools
fi

fetch "https://github.com/mapsforge/mapsforge/releases/download/0.27.0/mapsforge-map-writer-0.27.0-jar-with-dependencies.jar" \
      "tools/mapsforge-map-writer-0.27.0-jar-with-dependencies.jar"

for jar in mapsforge-map-reader mapsforge-map mapsforge-core; do
  fetch "https://repo1.maven.org/maven2/org/mapsforge/$jar/0.25.0/$jar-0.25.0.jar" \
        "tools/reader/$jar-0.25.0.jar"
done

echo "Tools ready. Java 21 and Python 3.11+ with osmium and shapely are still required."
