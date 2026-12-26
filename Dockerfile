FROM ghcr.io/astral-sh/uv:0.12.13@sha256:b485bd65cc2cf1c9a93b3554012c9c3778cf7b1b5fd3d3096ce9e1226c97e1e6 AS uv
FROM python:3.12.16-slim-trixie@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy
WORKDIR /app
COPY pyproject.toml uv.lock README.md LICENSE ./
COPY src ./src
# Install only locked wheels before building our own authored package.
RUN uv sync --frozen --extra service --no-install-project --no-build \
    && uv sync --frozen --extra service --no-editable --no-build-isolation \
    && uv sync --frozen --extra service --no-dev --no-editable --no-build-isolation

FROM python:3.12.16-slim-trixie@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b AS sqlite-build
ADD --checksum=sha256:1d9c4569215c99f8e8e1c4a8aa405a89105de45bb1ce010a6bfba9dfa74049e8 https://sqlite.org/2026/sqlite-autoconf-3550000.tar.gz /tmp/sqlite.tar.gz
COPY deploy/build_sqlite.sh /tmp/build-sqlite.sh
RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libc6-dev \
    && sh /tmp/build-sqlite.sh

FROM python:3.12.16-slim-trixie@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b
LABEL org.opencontainers.image.source="https://github.com/stefanrossmeier/llm-gateway" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="llm-gateway"
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends --only-upgrade \
      libc6=2.41-12+deb13u6 libc-bin=2.41-12+deb13u6 \
      libssl3t64=3.5.10-1~deb13u1 openssl=3.5.10-1~deb13u1 \
      openssl-provider-legacy=3.5.10-1~deb13u1 \
      passwd=1:4.17.5-0+deb13u1 login.defs=1:4.17.5-0+deb13u1 \
    && dpkg --compare-versions "$(dpkg-query -W -f='${Version}' libc6)" ge '2.41-12+deb13u6' \
    && test "$(dpkg-query -W -f='${Version}' libssl3t64)" = '3.5.10-1~deb13u1' \
    && test "$(dpkg-query -W -f='${Version}' passwd)" = '1:4.17.5-0+deb13u1' \
    && rm -rf /var/lib/apt/lists/*
# CPython's exact 3.12 backport of CVE-2026-124249; checksum fails closed.
ADD --checksum=sha256:59776649d6074a9bf6512e25b601f7318c0eeb43f14393e161fa1c401953b3a1 --chmod=0644 https://raw.githubusercontent.com/python/cpython/c43d8adf46d7a73d9d8d4a671aa8d3f15467aca4/Lib/http/cookiejar.py /usr/local/lib/python3.12/http/cookiejar.py
ADD --checksum=sha256:351e99200debf21461f8112e3143535dd59cb07c721226012246936b19aa9656 --chmod=0644 https://raw.githubusercontent.com/miss-islington/cpython/1f07d5754a8d33b5ca9026a7449c50ff251159ca/Lib/http/client.py /usr/local/lib/python3.12/http/client.py
ADD --checksum=sha256:ff4d9abd4fe9a01e74617547a9363d0f74e9d96cb0033a0e5eec30626ef387a5 --chmod=0644 https://raw.githubusercontent.com/python/cpython/f35432b25446370486b9c058eee1f5762f02373c/Lib/http/cookies.py /usr/local/lib/python3.12/http/cookies.py
COPY deploy/install_security_updates.sh /tmp/install-security-updates.sh
RUN sh /tmp/install-security-updates.sh && rm /tmp/install-security-updates.sh
# Replace Debian's older runtime library with the restricted upstream build.
COPY --from=sqlite-build /tmp/sqlite.deb /tmp/sqlite.deb
RUN dpkg -i /tmp/sqlite.deb && rm /tmp/sqlite.deb
RUN rm -rf /usr/local/lib/python3.12/site-packages/pip \
      /usr/local/lib/python3.12/site-packages/pip-*.dist-info \
      /usr/local/lib/python3.12/ensurepip /usr/local/bin/pip* \
    && groupadd --gid 10001 gateway \
    && useradd --uid 10001 --gid 10001 --no-create-home --home-dir /state gateway \
    && mkdir /state /config /run/gateway \
    && chown gateway:gateway /state /run/gateway \
    && chmod 700 /state /run/gateway
# No runtime package installation, login, PAM, Perl, mount or terminal utilities.
# Retain shared libraries needed by Python/locked wheels; never autoremove them.
# These Debian-essential tools are removed only inside this immutable image.
RUN DEBIAN_FRONTEND=noninteractive apt-get purge -y --allow-remove-essential \
      util-linux mount login passwd login.defs \
      libpam-modules libpam-modules-bin libpam-runtime libpam0g \
      libblkid1 libmount1 liblastlog2-2 libsmartcols1 \
      bsdutils ncurses-bin \
    && DEBIAN_FRONTEND=noninteractive apt-get purge -y --allow-remove-essential \
      apt libapt-pkg7.0 libudev1 perl-base
COPY --from=build /app/.venv /app/.venv
COPY LICENSE /app/LICENSE
ENV PATH=/app/.venv/bin:$PATH PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    HOME=/state TMPDIR=/state
USER 10001:10001
WORKDIR /state
STOPSIGNAL SIGTERM
ENTRYPOINT ["python", "-I", "-m", "llm_gateway.service.cli"]
CMD ["serve", "--project-config", "/config/project.yaml", "--state-dir", "/state", "--unix-socket", "/run/gateway/gateway.sock"]
