# Sandbox image for the node-24-react stack profile (ADR-0048, ADR-0050, ADR-0079).
# A React website built with Vite and TypeScript. Generated code runs here offline
# (--network none): every npm package it may use is preinstalled from the committed lockfile
# (install scripts disabled), with Node 24. Python, Playwright and headless Chromium for the
# platform's browser check come from the locally built python-3.12-web image, so build that
# first (scripts/sandbox.ps1 and CI do). The platform's check scripts live in
# /opt/agentflow/checks and are never part of a project.
#
# Build context: infrastructure/sandbox, so the browser check is the same file as
# python-3.12-web's.
FROM node:24-slim@sha256:873f586f3794f52281bd039bf02c048a0be08fde619338f9941bad1eb6b34530 AS node

FROM agentflow-sandbox/python-3.12-web:1

USER root
ENV NODE_ENV=development \
    NPM_CONFIG_UPDATE_NOTIFIER=false \
    PATH=/opt/deps/node_modules/.bin:/usr/local/bin:$PATH \
    NODE_PATH=/opt/deps/node_modules

# Node 24 in /usr/local/bin comes before the distribution's older nodejs in /usr/bin.
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/npm
RUN ln -sf /usr/local/lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm

COPY node-24-react/package.json node-24-react/package-lock.json /opt/deps/
RUN cd /opt/deps \
    && npm ci --ignore-scripts --no-audit --no-fund \
    && npm cache clean --force \
    && chmod -R a+rX /opt/deps

COPY python-3.12-web/checks/ui_smoke.py /opt/agentflow/checks/ui_smoke.py
RUN chmod a+r /opt/agentflow/checks/ui_smoke.py

USER 10001:10001
WORKDIR /work
