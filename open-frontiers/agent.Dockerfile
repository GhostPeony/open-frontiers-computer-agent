# SPDX-FileCopyrightText: Copyright (c) 2026 Open Frontiers
# SPDX-License-Identifier: Apache-2.0
# NVIDIA's published NOCA v0.0.2 agent image with this fork's agent code in place of the original.
FROM ghcr.io/nvidia/noca@sha256:b72c5ddfa7b297011f1c03fcdd43031c3ace462cb6cf85ee9b65a001ecd6596f
COPY --chown=root:root --chmod=u=rwX,go=rX agent/src/noca_agent /usr/local/lib/python3.12/dist-packages/noca_agent
