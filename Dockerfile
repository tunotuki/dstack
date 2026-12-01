# Test image for dstack: pinned bun and the locked dev dependencies.
# Dependencies live in /node_modules, a parent of /w, so a bind-mounted
# checkout at /w resolves them without a node_modules directory of its own:
#   docker build -t dstack-test .
#   docker run --rm -v "$PWD:/w" -w /w dstack-test sh -c 'bun tools/generate.mjs --check && bun test tests/'
FROM oven/bun:1.4.4
RUN apt-get update && apt-get install -y --no-install-recommends git jq ca-certificates \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /
COPY package.json bun.lock /
RUN bun install --frozen-lockfile
WORKDIR /w
