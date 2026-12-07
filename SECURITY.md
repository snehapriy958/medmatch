# Security policy

## Reporting a vulnerability

Please report suspected vulnerabilities privately to the repository maintainers. If GitHub private vulnerability reporting is enabled for this repository, use that channel. Do not include credentials, API keys, private keys, or real patient information in an issue or report.

Include the affected component, a concise description of the impact, and steps to reproduce using synthetic data. Allow maintainers time to investigate and prepare a fix before public disclosure.

## Supported versions

The maintained version is the current default branch. This repository is a research decision-support prototype and is not a medical device.

## Accepted security findings

The following CRITICAL/HIGH findings were present in the upstream image tags scanned by Trivy 0.76.2 on 2026-12-05. They are accepted temporarily because the scanner reported no fixed package version, except for the `stdlib` finding: Trivy reports Go fixes, but both tested pgvector tags still contain the vulnerable bundled `gosu` binary. A safe derived-image rebuild could not be tested because Docker Engine access was denied. This is not a risk acceptance for production deployment: use patched upstream tags when published, or rebuild the affected image with a maintained `gosu`, then rescan and remove resolved entries. The complete finding inventory, including findings with fixed versions, is in [`docs/archive/reports/security/TRIVY_FINDINGS_2026-12-05.md`](docs/archive/reports/security/TRIVY_FINDINGS_2026-12-05.md).

| Image tag | Introducing file | Severity | Package | Installed | Finding IDs |
|---|---|---:|---|---|---|
| pgvector/pgvector:pg17 | `docker-compose.yml` | CRITICAL | `libsqlite3-0` | `3.40.1-2+deb12u2` | CVE-2025-7458 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | CRITICAL | `libxml2` | `2.9.14+dfsg-1.3~deb12u6` | CVE-2026-6653 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | CRITICAL | `stdlib` (bundled `gosu`) | `v1.24.6` | CVE-2025-68121 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | CRITICAL | `zlib1g` | `1:1.2.13.dfsg-1` | CVE-2023-45853 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `bsdutils` | `1:2.38.1-5+deb12u3` | CVE-2026-53613 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `gzip` | `1.12-1` | CVE-2026-41992 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libacl1` | `2.3.1-3` | CVE-2026-54369 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libblkid1` | `2.38.1-5+deb12u3` | CVE-2026-53613 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libfdisk1` | `2.38.1-5+deb12u3` | CVE-2026-53613 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libgssapi-krb5-2` | `1.20.1-2+deb12u5` | CVE-2026-107364 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libgssapi-krb5-2` | `1.20.1-2+deb12u5` | CVE-2026-112315 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libgssapi-krb5-2` | `1.20.1-2+deb12u5` | CVE-2026-112316 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libgssapi-krb5-2` | `1.20.1-2+deb12u5` | CVE-2026-112317 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libgssapi-krb5-2` | `1.20.1-2+deb12u5` | CVE-2026-112318 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libgssapi-krb5-2` | `1.20.1-2+deb12u5` | CVE-2026-112319 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libgssapi-krb5-2` | `1.20.1-2+deb12u5` | CVE-2026-112320 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libgssapi-krb5-2` | `1.20.1-2+deb12u5` | CVE-2026-112321 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libgssapi-krb5-2` | `1.20.1-2+deb12u5` | CVE-2026-112322 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libgssapi-krb5-2` | `1.20.1-2+deb12u5` | CVE-2026-112323 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libgssapi-krb5-2` | `1.20.1-2+deb12u5` | CVE-2026-118380 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libgssapi-krb5-2` | `1.20.1-2+deb12u5` | CVE-2026-119079 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libgssapi-krb5-2` | `1.20.1-2+deb12u5` | CVE-2026-71199 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libgssapi-krb5-2` | `1.20.1-2+deb12u5` | CVE-2026-71200 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libk5crypto3` | `1.20.1-2+deb12u5` | CVE-2026-107364 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libk5crypto3` | `1.20.1-2+deb12u5` | CVE-2026-112315 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libk5crypto3` | `1.20.1-2+deb12u5` | CVE-2026-112316 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libk5crypto3` | `1.20.1-2+deb12u5` | CVE-2026-112317 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libk5crypto3` | `1.20.1-2+deb12u5` | CVE-2026-112318 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libk5crypto3` | `1.20.1-2+deb12u5` | CVE-2026-112319 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libk5crypto3` | `1.20.1-2+deb12u5` | CVE-2026-112320 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libk5crypto3` | `1.20.1-2+deb12u5` | CVE-2026-112321 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libk5crypto3` | `1.20.1-2+deb12u5` | CVE-2026-112322 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libk5crypto3` | `1.20.1-2+deb12u5` | CVE-2026-112323 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libk5crypto3` | `1.20.1-2+deb12u5` | CVE-2026-118380 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libk5crypto3` | `1.20.1-2+deb12u5` | CVE-2026-119079 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libk5crypto3` | `1.20.1-2+deb12u5` | CVE-2026-71199 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libk5crypto3` | `1.20.1-2+deb12u5` | CVE-2026-71200 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5-3` | `1.20.1-2+deb12u5` | CVE-2026-107364 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5-3` | `1.20.1-2+deb12u5` | CVE-2026-112315 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5-3` | `1.20.1-2+deb12u5` | CVE-2026-112316 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5-3` | `1.20.1-2+deb12u5` | CVE-2026-112317 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5-3` | `1.20.1-2+deb12u5` | CVE-2026-112318 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5-3` | `1.20.1-2+deb12u5` | CVE-2026-112319 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5-3` | `1.20.1-2+deb12u5` | CVE-2026-112320 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5-3` | `1.20.1-2+deb12u5` | CVE-2026-112321 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5-3` | `1.20.1-2+deb12u5` | CVE-2026-112322 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5-3` | `1.20.1-2+deb12u5` | CVE-2026-112323 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5-3` | `1.20.1-2+deb12u5` | CVE-2026-118380 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5-3` | `1.20.1-2+deb12u5` | CVE-2026-119079 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5-3` | `1.20.1-2+deb12u5` | CVE-2026-71199 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5-3` | `1.20.1-2+deb12u5` | CVE-2026-71200 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5support0` | `1.20.1-2+deb12u5` | CVE-2026-107364 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5support0` | `1.20.1-2+deb12u5` | CVE-2026-112315 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5support0` | `1.20.1-2+deb12u5` | CVE-2026-112316 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5support0` | `1.20.1-2+deb12u5` | CVE-2026-112317 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5support0` | `1.20.1-2+deb12u5` | CVE-2026-112318 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5support0` | `1.20.1-2+deb12u5` | CVE-2026-112319 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5support0` | `1.20.1-2+deb12u5` | CVE-2026-112320 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5support0` | `1.20.1-2+deb12u5` | CVE-2026-112321 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5support0` | `1.20.1-2+deb12u5` | CVE-2026-112322 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5support0` | `1.20.1-2+deb12u5` | CVE-2026-112323 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5support0` | `1.20.1-2+deb12u5` | CVE-2026-118380 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5support0` | `1.20.1-2+deb12u5` | CVE-2026-119079 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5support0` | `1.20.1-2+deb12u5` | CVE-2026-71199 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5support0` | `1.20.1-2+deb12u5` | CVE-2026-71200 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libldap-2.5-0` | `2.5.13+dfsg-5` | CVE-2023-2953 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libmount1` | `2.38.1-5+deb12u3` | CVE-2026-53613 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libncursesw6` | `6.4-4` | CVE-2025-69720 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libperl5.36` | `5.36.0-7+deb12u4` | CVE-2026-9538 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libsmartcols1` | `2.38.1-5+deb12u3` | CVE-2026-53613 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libsqlite3-0` | `3.40.1-2+deb12u2` | CVE-2026-11822 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libsqlite3-0` | `3.40.1-2+deb12u2` | CVE-2026-11824 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libsqlite3-0` | `3.40.1-2+deb12u2` | CVE-2026-119373 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libsqlite3-0` | `3.40.1-2+deb12u2` | CVE-2026-119374 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libsqlite3-0` | `3.40.1-2+deb12u2` | CVE-2026-119379 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libsystemd-shared` | `252.39-1~deb12u2` | CVE-2026-16742 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libsystemd0` | `252.39-1~deb12u2` | CVE-2026-16742 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libtinfo6` | `6.4-4` | CVE-2025-69720 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libudev1` | `252.39-1~deb12u2` | CVE-2026-16742 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libuuid1` | `2.38.1-5+deb12u3` | CVE-2026-53613 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libxml2` | `2.9.14+dfsg-1.3~deb12u6` | CVE-2026-74860 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libxml2` | `2.9.14+dfsg-1.3~deb12u6` | CVE-2026-86138 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libxml2` | `2.9.14+dfsg-1.3~deb12u6` | CVE-2026-86140 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libxml2` | `2.9.14+dfsg-1.3~deb12u6` | CVE-2026-86142 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libxml2` | `2.9.14+dfsg-1.3~deb12u6` | CVE-2026-86143 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libxml2` | `2.9.14+dfsg-1.3~deb12u6` | CVE-2026-86144 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `mount` | `2.38.1-5+deb12u3` | CVE-2026-53613 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `ncurses-base` | `6.4-4` | CVE-2025-69720 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `ncurses-bin` | `6.4-4` | CVE-2025-69720 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `perl` | `5.36.0-7+deb12u4` | CVE-2026-9538 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `perl-base` | `5.36.0-7+deb12u4` | CVE-2026-9538 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `perl-modules-5.36` | `5.36.0-7+deb12u4` | CVE-2026-9538 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `systemd` | `252.39-1~deb12u2` | CVE-2026-16742 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `util-linux` | `2.38.1-5+deb12u3` | CVE-2026-53613 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `util-linux-extra` | `2.38.1-5+deb12u3` | CVE-2026-53613 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `bsdutils` | `1:2.41.5-0+deb13u1` | CVE-2026-76642 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `bsdutils` | `1:2.41.5-0+deb13u1` | CVE-2026-78408 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `bsdutils` | `1:2.41.5-0+deb13u1` | CVE-2026-78409 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `bsdutils` | `1:2.41.5-0+deb13u1` | CVE-2026-78410 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libacl1` | `2.3.2-2+b1` | CVE-2026-54369 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libblkid1` | `2.41.5-0+deb13u1` | CVE-2026-76642 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libblkid1` | `2.41.5-0+deb13u1` | CVE-2026-78408 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libblkid1` | `2.41.5-0+deb13u1` | CVE-2026-78409 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libblkid1` | `2.41.5-0+deb13u1` | CVE-2026-78410 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `liblastlog2-2` | `2.41.5-0+deb13u1` | CVE-2026-76642 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `liblastlog2-2` | `2.41.5-0+deb13u1` | CVE-2026-78408 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `liblastlog2-2` | `2.41.5-0+deb13u1` | CVE-2026-78409 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `liblastlog2-2` | `2.41.5-0+deb13u1` | CVE-2026-78410 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libmount1` | `2.41.5-0+deb13u1` | CVE-2026-76642 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libmount1` | `2.41.5-0+deb13u1` | CVE-2026-78408 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libmount1` | `2.41.5-0+deb13u1` | CVE-2026-78409 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libmount1` | `2.41.5-0+deb13u1` | CVE-2026-78410 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libncursesw6` | `6.5+20250216-2` | CVE-2025-69720 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libsmartcols1` | `2.41.5-0+deb13u1` | CVE-2026-76642 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libsmartcols1` | `2.41.5-0+deb13u1` | CVE-2026-78408 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libsmartcols1` | `2.41.5-0+deb13u1` | CVE-2026-78409 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libsmartcols1` | `2.41.5-0+deb13u1` | CVE-2026-78410 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libsqlite3-0` | `3.46.1-7+deb13u2` | CVE-2026-119373 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libsqlite3-0` | `3.46.1-7+deb13u2` | CVE-2026-119374 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libsqlite3-0` | `3.46.1-7+deb13u2` | CVE-2026-119379 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libsystemd0` | `257.13-1~deb13u1` | CVE-2026-16742 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libtinfo6` | `6.5+20250216-2` | CVE-2025-69720 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libudev1` | `257.13-1~deb13u1` | CVE-2026-16742 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libuuid1` | `2.41.5-0+deb13u1` | CVE-2026-76642 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libuuid1` | `2.41.5-0+deb13u1` | CVE-2026-78408 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libuuid1` | `2.41.5-0+deb13u1` | CVE-2026-78409 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libuuid1` | `2.41.5-0+deb13u1` | CVE-2026-78410 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `login` | `1:4.16.0-2+really2.41.5-0+deb13u1` | CVE-2026-76642 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `login` | `1:4.16.0-2+really2.41.5-0+deb13u1` | CVE-2026-78408 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `login` | `1:4.16.0-2+really2.41.5-0+deb13u1` | CVE-2026-78409 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `login` | `1:4.16.0-2+really2.41.5-0+deb13u1` | CVE-2026-78410 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `mount` | `2.41.5-0+deb13u1` | CVE-2026-76642 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `mount` | `2.41.5-0+deb13u1` | CVE-2026-78408 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `mount` | `2.41.5-0+deb13u1` | CVE-2026-78409 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `mount` | `2.41.5-0+deb13u1` | CVE-2026-78410 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `ncurses-base` | `6.5+20250216-2` | CVE-2025-69720 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `ncurses-bin` | `6.5+20250216-2` | CVE-2025-69720 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `perl-base` | `5.40.1-6+deb13u1` | CVE-2026-9538 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `util-linux` | `2.41.5-0+deb13u1` | CVE-2026-76642 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `util-linux` | `2.41.5-0+deb13u1` | CVE-2026-78408 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `util-linux` | `2.41.5-0+deb13u1` | CVE-2026-78409 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `util-linux` | `2.41.5-0+deb13u1` | CVE-2026-78410 |
