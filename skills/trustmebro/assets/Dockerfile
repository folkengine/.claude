# trustmebro scanner image.
# Every scanner /trustmebro uses, pinned and checksum-verified, so scans of an
# untrusted repo run in a throwaway container with no access to your home
# folder, keys, or (for most steps) the network.
#
# Bump a version: change its ARG and both of its SHA256 lines (take them from
# the project's own release checksum file), then rerun `sandbox.sh build`.

# ---------------------------------------------------------------- fetch stage
FROM debian:bookworm-slim AS fetch
ARG TARGETARCH
ARG BETTERLEAKS_VERSION=1.10.1
ARG BETTERLEAKS_SHA256_arm64=62a63199f9f61a6b5e5a6f58f048493db20fbc8c770014f4d903a4d97886e1bf
ARG BETTERLEAKS_SHA256_amd64=c174b42d7aa60caf58c0c3e555c0e4bed01fe6b0d99a412bce777b5af4ce913e
ARG OSV_VERSION=2.7.1
ARG OSV_SHA256_arm64=983d22fbad9724514e3fcc6acc83b5fa64c5ffa6b0d9f510028f22c1b223ff81
ARG OSV_SHA256_amd64=fb7dab19a8bd9bbe5c3189f09d4b7ee1820c9553a23bac202648a56efd2f6ee8
ARG TRIVY_VERSION=0.77.0
ARG TRIVY_SHA256_arm64=fd74c0251b136a68532f1cdbe38c3a52c2da1b4f11b0b81f643babfbc36ca595
ARG TRIVY_SHA256_amd64=c9504e6ff8184b91e8e7266c84ad8538f76347f1e5488e07cb083855883cd9a6

RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /dl
RUN set -eu; \
    case "$TARGETARCH" in \
      arm64) BL=linux_arm64; OSV=linux_arm64; TR=Linux-ARM64; \
             BLS=$BETTERLEAKS_SHA256_arm64; OSVS=$OSV_SHA256_arm64; TRS=$TRIVY_SHA256_arm64 ;; \
      amd64) BL=linux_x64; OSV=linux_amd64; TR=Linux-64bit; \
             BLS=$BETTERLEAKS_SHA256_amd64; OSVS=$OSV_SHA256_amd64; TRS=$TRIVY_SHA256_amd64 ;; \
      *) echo "unsupported arch $TARGETARCH" >&2; exit 1 ;; \
    esac; \
    curl -fsSL -o bl.tgz "https://github.com/betterleaks/betterleaks/releases/download/v${BETTERLEAKS_VERSION}/betterleaks_${BETTERLEAKS_VERSION}_${BL}.tar.gz"; \
    echo "$BLS  bl.tgz" | sha256sum -c -; \
    tar -xzf bl.tgz betterleaks; \
    curl -fsSL -o osv-scanner "https://github.com/google/osv-scanner/releases/download/v${OSV_VERSION}/osv-scanner_${OSV}"; \
    echo "$OSVS  osv-scanner" | sha256sum -c -; \
    curl -fsSL -o trivy.tgz "https://github.com/aquasecurity/trivy/releases/download/v${TRIVY_VERSION}/trivy_${TRIVY_VERSION}_${TR}.tar.gz"; \
    echo "$TRS  trivy.tgz" | sha256sum -c -; \
    tar -xzf trivy.tgz trivy; \
    chmod 0755 betterleaks osv-scanner trivy; \
    mkdir rules; \
    curl -fsSL -o rules/security-audit.yml https://semgrep.dev/c/p/security-audit; \
    curl -fsSL -o rules/secrets.yml https://semgrep.dev/c/p/secrets; \
    test -s rules/security-audit.yml && test -s rules/secrets.yml

# ---------------------------------------------------------------- final image
FROM python:3.12-slim-bookworm
ARG SEMGREP_VERSION=1.189.0
ARG BANDIT_VERSION=1.9.4
ARG ZIZMOR_VERSION=1.33.1
ARG GUARDDOG_VERSION=3.2.0

RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# semgrep/bandit/zizmor in one venv, guarddog in its own (it pins its own semgrep).
RUN python -m venv /opt/tools && /opt/tools/bin/pip install --no-cache-dir \
      "semgrep==${SEMGREP_VERSION}" "bandit==${BANDIT_VERSION}" "zizmor==${ZIZMOR_VERSION}" \
    && python -m venv /opt/guarddog && /opt/guarddog/bin/pip install --no-cache-dir \
      "guarddog==${GUARDDOG_VERSION}" \
    && ln -s /opt/tools/bin/semgrep /opt/tools/bin/bandit /opt/tools/bin/zizmor /usr/local/bin/ \
    && ln -s /opt/guarddog/bin/guarddog /usr/local/bin/

COPY --from=fetch /dl/betterleaks /dl/osv-scanner /dl/trivy /usr/local/bin/
COPY --from=fetch /dl/rules /opt/rules
COPY gitconfig /etc/gitconfig

# /scratch backs an anonymous volume: a writable throwaway copy of the repo.
RUN mkdir -m 1777 /scratch /cache

ENV HOME=/tmp \
    GIT_LFS_SKIP_SMUDGE=1 \
    SEMGREP_SEND_METRICS=off \
    SEMGREP_ENABLE_VERSION_CHECK=0 \
    PYTHONDONTWRITEBYTECODE=1

USER 10001:10001
WORKDIR /tmp
LABEL org.opencontainers.image.title="trustmebro-scanner" \
      org.opencontainers.image.description="Pinned static scanners for the /trustmebro skill"
