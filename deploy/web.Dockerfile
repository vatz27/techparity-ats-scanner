# syntax=docker/dockerfile:1
# TechParity web: the React build served by Caddy, which also terminates HTTPS and proxies /api to the API container.
# Built from the repo root (deploy/docker-compose.yml sets context: ..), so it can read frontend/ and deploy/.

# 1. Static build. The output is the same on every architecture, so under buildx this stage runs natively (fast) even
#    when the final image is for another platform.
FROM --platform=$BUILDPLATFORM node:22-alpine AS build
WORKDIR /src
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build
COPY deploy/Caddyfile deploy/csp-hashes.mjs /tmp/deploy/
RUN node /tmp/deploy/csp-hashes.mjs dist /tmp/deploy/Caddyfile /tmp/Caddyfile

# 2. Caddy with the built site and the Caddyfile (script hashes filled in).
FROM caddy:2.11.9-alpine
COPY --from=build /tmp/Caddyfile /etc/caddy/Caddyfile
COPY --from=build /src/dist /srv
# Fails the build on a Caddyfile syntax error, not the deploy. adapt only parses; it doesn't touch the network.
RUN DOMAIN=localhost caddy adapt --config /etc/caddy/Caddyfile --adapter caddyfile > /dev/null
