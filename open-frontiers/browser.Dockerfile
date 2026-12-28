# SPDX-FileCopyrightText: Copyright (c) 2026 Open Frontiers
# SPDX-License-Identifier: Apache-2.0
# Builds the browser service on the same Ubuntu release that NOCA's virtual machine runs.
FROM ubuntu:24.04 AS build
RUN apt-get update && apt-get install -y --no-install-recommends python3.12-venv python3-dev binutils gcc libc6-dev ca-certificates
WORKDIR /src/controllers
RUN python3 -m venv /venv
COPY controllers/requirements.txt controllers/requirements-build.txt ./
COPY controllers/computer_controller/requirements.txt computer_controller/
RUN /venv/bin/pip install --no-cache-dir -r requirements-build.txt
COPY controllers/ ./
RUN PATH=/venv/bin:$PATH python -m PyInstaller scripts/browser_controller_linux.spec --noconfirm --distpath /out --workpath /tmp/work

FROM scratch
COPY --from=build /out/browser_controller /
