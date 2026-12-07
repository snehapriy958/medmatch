# Trivy findings (2026-12-05)

Generated from Trivy 0.76.2 JSON scans. Repository filesystem scanning covered tracked source/manifests. The image scans below inspect the referenced upstream/base-image tags, not complete MedMatch-built images. Docker Engine was unavailable locally, so built app images could not be produced or scanned.

## Repository scan

The repository filesystem scan returned no CRITICAL or HIGH vulnerabilities for its npm, pip, or Maven targets. Trivy returned metadata entries without severity for those targets; these are not included as CRITICAL/HIGH findings.

## Image findings

Every CRITICAL/HIGH result is listed below. “Unfixed” means Trivy supplied no fixed version for that scan. Image tags are mutable; results reflect the remote tag content pulled during this scan.

| Image tag | Introducing file | Severity | Package | Installed | Fixed | Finding |
|---|---|---:|---|---|---|---|
| flyway/flyway:10-alpine | `docker-compose.yml` | CRITICAL | `gnutls` | `3.8.5-r0` | `3.8.13-r0` | CVE-2026-33845 |
| flyway/flyway:10-alpine | `docker-compose.yml` | CRITICAL | `gnutls` | `3.8.5-r0` | `3.8.13-r0` | CVE-2026-42010 |
| flyway/flyway:10-alpine | `docker-compose.yml` | CRITICAL | `io.netty:netty-handler` | `4.1.94.Final` | `4.2.17.Final, 4.1.137.Final` | CVE-2026-75595 |
| flyway/flyway:10-alpine | `docker-compose.yml` | CRITICAL | `libcrypto3` | `3.3.2-r1` | `3.3.7-r0` | CVE-2026-31789 |
| flyway/flyway:10-alpine | `docker-compose.yml` | CRITICAL | `libssl3` | `3.3.2-r1` | `3.3.7-r0` | CVE-2026-31789 |
| flyway/flyway:10-alpine | `docker-compose.yml` | CRITICAL | `openssl` | `3.3.2-r1` | `3.3.7-r0` | CVE-2026-31789 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `com.databricks:databricks-jdbc` | `2.6.38` | `2.6.40` | CVE-2024-49194 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `com.fasterxml.jackson.core:jackson-core` | `2.15.2` | `2.18.8, 2.21.4` | CVE-2026-68494 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `com.fasterxml.jackson.core:jackson-core` | `2.15.2` | `2.21.7, 2.22.3, 2.18.11` | CVE-2026-89425 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `com.fasterxml.jackson.core:jackson-core` | `2.16.0` | `2.18.8, 2.21.4` | CVE-2026-68494 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `com.fasterxml.jackson.core:jackson-core` | `2.16.0` | `2.21.7, 2.22.3, 2.18.11` | CVE-2026-89425 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `com.fasterxml.jackson.core:jackson-databind` | `2.15.2` | `2.18.8, 3.1.4, 2.21.4` | CVE-2026-54512 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `com.fasterxml.jackson.core:jackson-databind` | `2.15.2` | `2.18.8, 2.21.4, 3.1.4` | CVE-2026-54513 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `com.fasterxml.jackson.core:jackson-databind` | `2.15.2` | `2.18.10, 2.21.6, 2.22.2` | CVE-2026-68497 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `com.fasterxml.jackson.core:jackson-databind` | `2.15.2` | `2.18.11, 2.21.7, 2.22.3` | CVE-2026-91776 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `com.fasterxml.jackson.core:jackson-databind` | `2.15.2` | `2.21.7, 2.18.11, 2.22.3` | CVE-2026-91777 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `com.fasterxml.jackson.core:jackson-databind` | `2.16.0` | `2.18.8, 3.1.4, 2.21.4` | CVE-2026-54512 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `com.fasterxml.jackson.core:jackson-databind` | `2.16.0` | `2.18.8, 2.21.4, 3.1.4` | CVE-2026-54513 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `com.fasterxml.jackson.core:jackson-databind` | `2.16.0` | `2.18.10, 2.21.6, 2.22.2` | CVE-2026-68497 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `com.fasterxml.jackson.core:jackson-databind` | `2.16.0` | `2.18.11, 2.21.7, 2.22.3` | CVE-2026-91776 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `com.fasterxml.jackson.core:jackson-databind` | `2.16.0` | `2.21.7, 2.18.11, 2.22.3` | CVE-2026-91777 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `com.google.guava:guava` | `30.1.1-jre` | `33.7.2-android` | CVE-2026-102554 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `com.google.guava:guava` | `33.3.0-jre` | `33.7.2-android` | CVE-2026-102554 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `com.microsoft.sqlserver:mssql-jdbc` | `12.6.3` | `10.2.4.jre11, 11.2.4.jre11, 12.2.1.jre11, 12.6.5.jre11, 12.8.2.jre11, 12.10.2.jre11, 13.2.1.jre11` | CVE-2025-59250 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `com.microsoft.sqlserver:mssql-jdbc` | `12.6.3.jre11` | `10.2.4.jre11, 11.2.4.jre11, 12.2.1.jre11, 12.6.5.jre11, 12.8.2.jre11, 12.10.2.jre11, 13.2.1.jre11` | CVE-2025-59250 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `gnupg` | `2.4.5-r0` | `2.4.9-r0` | CVE-2025-68973 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `gnupg-dirmngr` | `2.4.5-r0` | `2.4.9-r0` | CVE-2025-68973 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `gnupg-gpgconf` | `2.4.5-r0` | `2.4.9-r0` | CVE-2025-68973 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `gnupg-keyboxd` | `2.4.5-r0` | `2.4.9-r0` | CVE-2025-68973 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `gnupg-utils` | `2.4.5-r0` | `2.4.9-r0` | CVE-2025-68973 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `gnupg-wks-client` | `2.4.5-r0` | `2.4.9-r0` | CVE-2025-68973 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `gnutls` | `3.8.5-r0` | `3.8.12-r0` | CVE-2025-32988 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `gnutls` | `3.8.5-r0` | `3.8.12-r0` | CVE-2025-32990 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `gnutls` | `3.8.5-r0` | `3.8.12-r0` | CVE-2026-1584 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `gnutls` | `3.8.5-r0` | `3.8.13-r0` | CVE-2026-33846 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `gnutls` | `3.8.5-r0` | `3.8.13-r0` | CVE-2026-3833 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `gnutls` | `3.8.5-r0` | `3.8.13-r0` | CVE-2026-42009 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `gpg` | `2.4.5-r0` | `2.4.9-r0` | CVE-2025-68973 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `gpg-agent` | `2.4.5-r0` | `2.4.9-r0` | CVE-2025-68973 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `gpg-wks-server` | `2.4.5-r0` | `2.4.9-r0` | CVE-2025-68973 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `gpgsm` | `2.4.5-r0` | `2.4.9-r0` | CVE-2025-68973 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `gpgv` | `2.4.5-r0` | `2.4.9-r0` | CVE-2025-68973 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `io.grpc:grpc-netty-shaded` | `1.68.0` | `1.75.0` | CVE-2025-55163 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `io.netty:netty-handler` | `4.1.94.Final` | `4.1.118.Final` | CVE-2025-24970 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `io.netty:netty-handler` | `4.1.94.Final` | `4.2.15.Final, 4.1.135.Final` | CVE-2026-44249 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `io.netty:netty-handler` | `4.1.94.Final` | `4.2.15.Final, 4.1.135.Final` | CVE-2026-45416 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `io.netty:netty-handler` | `4.1.94.Final` | `4.2.15.Final, 4.1.135.Final` | CVE-2026-50010 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `libcrypto3` | `3.3.2-r1` | `3.3.3-r0` | CVE-2024-12797 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `libcrypto3` | `3.3.2-r1` | `3.3.6-r0` | CVE-2025-15467 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `libcrypto3` | `3.3.2-r1` | `3.3.6-r0` | CVE-2025-69421 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `libcrypto3` | `3.3.2-r1` | `3.3.7-r0` | CVE-2026-28387 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `libcrypto3` | `3.3.2-r1` | `3.3.7-r0` | CVE-2026-28388 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `libcrypto3` | `3.3.2-r1` | `3.3.7-r0` | CVE-2026-28389 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `libcrypto3` | `3.3.2-r1` | `3.3.7-r0` | CVE-2026-28390 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `libexpat` | `2.6.4-r0` | `2.7.2-r0` | CVE-2025-59375 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `libexpat` | `2.6.4-r0` | `2.7.4-r0` | CVE-2026-25210 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `libexpat` | `2.6.4-r0` | `2.8.1-r0` | CVE-2026-45186 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `libpng` | `1.6.44-r0` | `1.6.53-r0` | CVE-2025-64720 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `libpng` | `1.6.44-r0` | `1.6.53-r0` | CVE-2025-65018 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `libpng` | `1.6.44-r0` | `1.6.53-r0` | CVE-2025-66293 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `libpng` | `1.6.44-r0` | `1.6.54-r0` | CVE-2026-22695 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `libpng` | `1.6.44-r0` | `1.6.54-r0` | CVE-2026-22801 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `libpng` | `1.6.44-r0` | `1.6.55-r0` | CVE-2026-25646 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `libssl3` | `3.3.2-r1` | `3.3.3-r0` | CVE-2024-12797 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `libssl3` | `3.3.2-r1` | `3.3.6-r0` | CVE-2025-15467 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `libssl3` | `3.3.2-r1` | `3.3.6-r0` | CVE-2025-69421 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `libssl3` | `3.3.2-r1` | `3.3.7-r0` | CVE-2026-28387 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `libssl3` | `3.3.2-r1` | `3.3.7-r0` | CVE-2026-28388 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `libssl3` | `3.3.2-r1` | `3.3.7-r0` | CVE-2026-28389 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `libssl3` | `3.3.2-r1` | `3.3.7-r0` | CVE-2026-28390 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `musl` | `1.2.5-r0` | `1.2.5-r1` | CVE-2025-26519 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `musl` | `1.2.5-r0` | `1.2.5-r4` | CVE-2026-107891 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `musl` | `1.2.5-r0` | `1.2.5-r3` | CVE-2026-40200 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `musl-utils` | `1.2.5-r0` | `1.2.5-r1` | CVE-2025-26519 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `musl-utils` | `1.2.5-r0` | `1.2.5-r4` | CVE-2026-107891 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `musl-utils` | `1.2.5-r0` | `1.2.5-r3` | CVE-2026-40200 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `net.snowflake:snowflake-jdbc` | `3.20.0` | `3.22.0` | CVE-2025-24789 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `openssl` | `3.3.2-r1` | `3.3.3-r0` | CVE-2024-12797 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `openssl` | `3.3.2-r1` | `3.3.6-r0` | CVE-2025-15467 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `openssl` | `3.3.2-r1` | `3.3.6-r0` | CVE-2025-69421 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `openssl` | `3.3.2-r1` | `3.3.7-r0` | CVE-2026-28387 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `openssl` | `3.3.2-r1` | `3.3.7-r0` | CVE-2026-28388 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `openssl` | `3.3.2-r1` | `3.3.7-r0` | CVE-2026-28389 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `openssl` | `3.3.2-r1` | `3.3.7-r0` | CVE-2026-28390 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `org.postgresql:postgresql` | `42.7.2` | `42.7.11` | CVE-2026-42198 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `sqlite-libs` | `3.45.3-r1` | `3.45.3-r2` | CVE-2025-29087 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `sqlite-libs` | `3.45.3-r1` | `3.45.3-r3` | CVE-2025-6965 |
| flyway/flyway:10-alpine | `docker-compose.yml` | HIGH | `zlib` | `1.3.1-r1` | `1.3.2-r0` | CVE-2026-22184 |
| nginx:1.31.8-alpine-slim | `infra/docker/frontend.Dockerfile` | HIGH | `busybox` | `1.37.0-r31` | `1.37.0-r32` | CVE-2026-140044 |
| nginx:1.31.8-alpine-slim | `infra/docker/frontend.Dockerfile` | HIGH | `busybox-binsh` | `1.37.0-r31` | `1.37.0-r32` | CVE-2026-140044 |
| nginx:1.31.8-alpine-slim | `infra/docker/frontend.Dockerfile` | HIGH | `libcrypto3` | `3.5.9-r0` | `3.5.10-r0` | CVE-2026-107494 |
| nginx:1.31.8-alpine-slim | `infra/docker/frontend.Dockerfile` | HIGH | `libcrypto3` | `3.5.9-r0` | `3.5.9-r2` | CVE-2026-124709 |
| nginx:1.31.8-alpine-slim | `infra/docker/frontend.Dockerfile` | HIGH | `libssl3` | `3.5.9-r0` | `3.5.10-r0` | CVE-2026-107494 |
| nginx:1.31.8-alpine-slim | `infra/docker/frontend.Dockerfile` | HIGH | `libssl3` | `3.5.9-r0` | `3.5.9-r2` | CVE-2026-124709 |
| nginx:1.31.8-alpine-slim | `infra/docker/frontend.Dockerfile` | HIGH | `ssl_client` | `1.37.0-r31` | `1.37.0-r32` | CVE-2026-140044 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | CRITICAL | `cross-spawn` | `7.0.6` | `7.1.0, 6.0.7` | CVE-2026-137199 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `brace-expansion` | `2.0.2` | `5.0.10, 3.0.7, 2.1.5, 1.1.19` | CVE-2026-102276 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `brace-expansion` | `2.0.2` | `5.0.11, 3.0.8, 2.1.6, 1.1.20` | CVE-2026-102278 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `brace-expansion` | `2.0.2` | `5.0.7, 1.1.16, 2.1.2` | CVE-2026-13149 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `brace-expansion` | `2.0.2` | `5.0.8, 3.0.3, 2.1.3, 1.1.17` | CVE-2026-14257 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `brace-expansion` | `2.0.2` | `1.1.18, 2.1.4, 3.0.6, 5.0.9` | CVE-2026-69152 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `cross-spawn` | `7.0.6` | `7.1.0, 6.0.7` | CVE-2026-137198 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `ip-address` | `10.1.0` | `10.3.1` | CVE-2026-69192 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `pacote` | `19.0.2` | `21.5.1` | CVE-2026-9496 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `pacote` | `20.0.1` | `21.5.1` | CVE-2026-9496 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `picomatch` | `4.0.3` | `4.0.4, 3.0.2, 2.3.2` | CVE-2026-33671 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `sigstore` | `3.1.0` | `4.1.1` | CVE-2026-48815 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `tar` | `7.5.22` | `8.0.0` | CVE-2026-140230 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `tar` | `7.5.22` | `8.0.0` | CVE-2026-140231 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `tar` | `7.5.22` | `8.0.0` | CVE-2026-140234 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `tar` | `7.5.22` | `8.0.0` | CVE-2026-140235 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `tar` | `7.5.22` | `8.0.0` | CVE-2026-140236 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `tar` | `7.5.22` | `8.0.0` | CVE-2026-140238 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `tar` | `7.5.22` | `8.0.0` | CVE-2026-140239 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `tar` | `7.5.22` | `8.0.2` | CVE-2026-140240 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `tar` | `7.5.22` | `8.0.0` | CVE-2026-140241 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `tar` | `7.5.22` | `7.5.24` | CVE-2026-140242 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `tar` | `7.5.22` | `8.0.0` | CVE-2026-140244 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `tar` | `7.5.22` | `8.0.0` | CVE-2026-140245 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `tar` | `7.5.22` | `8.0.0` | CVE-2026-140246 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `tar` | `7.5.22` | `8.0.0` | CVE-2026-140247 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `tar` | `7.5.22` | `8.0.0` | CVE-2026-140248 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `tar` | `7.5.22` | `8.0.0` | CVE-2026-140249 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `tar` | `7.5.22` | `8.0.0` | CVE-2026-140250 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `tar` | `7.5.22` | `8.0.0` | CVE-2026-140251 |
| node:22-alpine | `infra/docker/frontend.Dockerfile` | HIGH | `tar` | `7.5.22` | `8.0.0` | CVE-2026-140252 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | CRITICAL | `libsqlite3-0` | `3.40.1-2+deb12u2` | `Unfixed` | CVE-2025-7458 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | CRITICAL | `libxml2` | `2.9.14+dfsg-1.3~deb12u6` | `Unfixed` | CVE-2026-6653 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | CRITICAL | `stdlib` | `v1.24.6` | `1.24.13, 1.25.7, 1.26.0-rc.3` | CVE-2025-68121 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | CRITICAL | `zlib1g` | `1:1.2.13.dfsg-1` | `Unfixed` | CVE-2023-45853 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `bsdutils` | `1:2.38.1-5+deb12u3` | `Unfixed` | CVE-2026-53613 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `gzip` | `1.12-1` | `Unfixed` | CVE-2026-41992 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libacl1` | `2.3.1-3` | `Unfixed` | CVE-2026-54369 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libblkid1` | `2.38.1-5+deb12u3` | `Unfixed` | CVE-2026-53613 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libfdisk1` | `2.38.1-5+deb12u3` | `Unfixed` | CVE-2026-53613 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libgssapi-krb5-2` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-107364 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libgssapi-krb5-2` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112315 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libgssapi-krb5-2` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112316 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libgssapi-krb5-2` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112317 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libgssapi-krb5-2` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112318 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libgssapi-krb5-2` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112319 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libgssapi-krb5-2` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112320 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libgssapi-krb5-2` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112321 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libgssapi-krb5-2` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112322 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libgssapi-krb5-2` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112323 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libgssapi-krb5-2` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-118380 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libgssapi-krb5-2` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-119079 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libgssapi-krb5-2` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-71199 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libgssapi-krb5-2` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-71200 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libk5crypto3` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-107364 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libk5crypto3` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112315 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libk5crypto3` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112316 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libk5crypto3` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112317 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libk5crypto3` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112318 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libk5crypto3` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112319 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libk5crypto3` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112320 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libk5crypto3` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112321 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libk5crypto3` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112322 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libk5crypto3` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112323 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libk5crypto3` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-118380 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libk5crypto3` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-119079 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libk5crypto3` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-71199 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libk5crypto3` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-71200 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5-3` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-107364 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5-3` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112315 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5-3` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112316 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5-3` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112317 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5-3` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112318 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5-3` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112319 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5-3` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112320 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5-3` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112321 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5-3` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112322 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5-3` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112323 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5-3` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-118380 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5-3` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-119079 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5-3` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-71199 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5-3` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-71200 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5support0` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-107364 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5support0` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112315 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5support0` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112316 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5support0` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112317 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5support0` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112318 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5support0` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112319 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5support0` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112320 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5support0` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112321 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5support0` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112322 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5support0` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-112323 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5support0` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-118380 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5support0` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-119079 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5support0` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-71199 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libkrb5support0` | `1.20.1-2+deb12u5` | `Unfixed` | CVE-2026-71200 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libldap-2.5-0` | `2.5.13+dfsg-5` | `Unfixed` | CVE-2023-2953 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libmount1` | `2.38.1-5+deb12u3` | `Unfixed` | CVE-2026-53613 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libncursesw6` | `6.4-4` | `Unfixed` | CVE-2025-69720 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libpam-modules` | `1.5.2-6+deb12u2` | `1.5.2-6+deb12u3` | CVE-2025-6020 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libpam-modules-bin` | `1.5.2-6+deb12u2` | `1.5.2-6+deb12u3` | CVE-2025-6020 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libpam-runtime` | `1.5.2-6+deb12u2` | `1.5.2-6+deb12u3` | CVE-2025-6020 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libpam0g` | `1.5.2-6+deb12u2` | `1.5.2-6+deb12u3` | CVE-2025-6020 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libperl5.36` | `5.36.0-7+deb12u4` | `Unfixed` | CVE-2026-9538 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libsmartcols1` | `2.38.1-5+deb12u3` | `Unfixed` | CVE-2026-53613 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libsqlite3-0` | `3.40.1-2+deb12u2` | `Unfixed` | CVE-2026-11822 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libsqlite3-0` | `3.40.1-2+deb12u2` | `Unfixed` | CVE-2026-11824 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libsqlite3-0` | `3.40.1-2+deb12u2` | `Unfixed` | CVE-2026-119373 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libsqlite3-0` | `3.40.1-2+deb12u2` | `Unfixed` | CVE-2026-119374 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libsqlite3-0` | `3.40.1-2+deb12u2` | `Unfixed` | CVE-2026-119379 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libsystemd-shared` | `252.39-1~deb12u2` | `Unfixed` | CVE-2026-16742 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libsystemd0` | `252.39-1~deb12u2` | `Unfixed` | CVE-2026-16742 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libtinfo6` | `6.4-4` | `Unfixed` | CVE-2025-69720 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libudev1` | `252.39-1~deb12u2` | `Unfixed` | CVE-2026-16742 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libuuid1` | `2.38.1-5+deb12u3` | `Unfixed` | CVE-2026-53613 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libxml2` | `2.9.14+dfsg-1.3~deb12u6` | `Unfixed` | CVE-2026-74860 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libxml2` | `2.9.14+dfsg-1.3~deb12u6` | `Unfixed` | CVE-2026-86138 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libxml2` | `2.9.14+dfsg-1.3~deb12u6` | `Unfixed` | CVE-2026-86140 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libxml2` | `2.9.14+dfsg-1.3~deb12u6` | `Unfixed` | CVE-2026-86142 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libxml2` | `2.9.14+dfsg-1.3~deb12u6` | `Unfixed` | CVE-2026-86143 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libxml2` | `2.9.14+dfsg-1.3~deb12u6` | `Unfixed` | CVE-2026-86144 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `libzstd1` | `1.5.4+dfsg2-5` | `1.5.4+dfsg2-5+deb12u1` | CVE-2026-124851 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `mount` | `2.38.1-5+deb12u3` | `Unfixed` | CVE-2026-53613 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `ncurses-base` | `6.4-4` | `Unfixed` | CVE-2025-69720 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `ncurses-bin` | `6.4-4` | `Unfixed` | CVE-2025-69720 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `perl` | `5.36.0-7+deb12u4` | `Unfixed` | CVE-2026-9538 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `perl-base` | `5.36.0-7+deb12u4` | `Unfixed` | CVE-2026-9538 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `perl-modules-5.36` | `5.36.0-7+deb12u4` | `Unfixed` | CVE-2026-9538 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `stdlib` | `v1.24.6` | `1.24.12, 1.25.6` | CVE-2025-61726 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `stdlib` | `v1.24.6` | `1.24.11, 1.25.5` | CVE-2025-61729 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `stdlib` | `v1.24.6` | `1.26.10, 1.27.3` | CVE-2026-111943 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `stdlib` | `v1.24.6` | `1.25.8, 1.26.1` | CVE-2026-25679 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `stdlib` | `v1.24.6` | `1.25.11, 1.26.4` | CVE-2026-27145 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `stdlib` | `v1.24.6` | `1.25.9, 1.26.2` | CVE-2026-32280 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `stdlib` | `v1.24.6` | `1.25.9, 1.26.2` | CVE-2026-32281 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `stdlib` | `v1.24.6` | `1.25.9, 1.26.2` | CVE-2026-32283 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `stdlib` | `v1.24.6` | `1.25.10, 1.26.3` | CVE-2026-33811 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `stdlib` | `v1.24.6` | `1.25.10, 1.26.3` | CVE-2026-33814 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `stdlib` | `v1.24.6` | `1.25.13, 1.26.6, 1.27.0-rc.3` | CVE-2026-33818 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `stdlib` | `v1.24.6` | `1.25.10, 1.26.3` | CVE-2026-39820 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `stdlib` | `v1.24.6` | `1.25.13, 1.26.6, 1.27.0-rc.3` | CVE-2026-39821 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `stdlib` | `v1.24.6` | `1.25.12, 1.26.5, 1.27.0-rc.2` | CVE-2026-39822 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `stdlib` | `v1.24.6` | `1.25.10, 1.26.3` | CVE-2026-39836 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `stdlib` | `v1.24.6` | `1.25.10, 1.26.3` | CVE-2026-42499 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `stdlib` | `v1.24.6` | `1.25.11, 1.26.4` | CVE-2026-42504 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `stdlib` | `v1.24.6` | `1.25.13, 1.26.6, 1.27.0-rc.3` | CVE-2026-56853 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `stdlib` | `v1.24.6` | `1.25.13, 1.26.6, 1.27.0-rc.3` | CVE-2026-56858 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `stdlib` | `v1.24.6` | `1.25.13, 1.26.6, 1.27.0-rc.3` | CVE-2026-56859 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `stdlib` | `v1.24.6` | `1.25.13, 1.26.6, 1.27.0-rc.3` | CVE-2026-56860 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `stdlib` | `v1.24.6` | `1.25.13, 1.26.6, 1.27.0-rc.3` | CVE-2026-56862 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `stdlib` | `v1.24.6` | `1.26.9, 1.27.2` | CVE-2026-78667 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `stdlib` | `v1.24.6` | `1.26.9, 1.27.2` | CVE-2026-78669 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `stdlib` | `v1.24.6` | `1.26.9, 1.27.2` | CVE-2026-97031 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `systemd` | `252.39-1~deb12u2` | `Unfixed` | CVE-2026-16742 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `util-linux` | `2.38.1-5+deb12u3` | `Unfixed` | CVE-2026-53613 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `util-linux-extra` | `2.38.1-5+deb12u3` | `Unfixed` | CVE-2026-53613 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `zlib1g` | `1:1.2.13.dfsg-1` | `1:1.2.13.dfsg-1+deb12u1` | CVE-2026-85091 |
| pgvector/pgvector:pg17 | `docker-compose.yml` | HIGH | `zstd` | `1.5.4+dfsg2-5` | `1.5.4+dfsg2-5+deb12u1` | CVE-2026-124851 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `bsdutils` | `1:2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-76642 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `bsdutils` | `1:2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-78408 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `bsdutils` | `1:2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-78409 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `bsdutils` | `1:2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-78410 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libacl1` | `2.3.2-2+b1` | `Unfixed` | CVE-2026-54369 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libblkid1` | `2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-76642 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libblkid1` | `2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-78408 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libblkid1` | `2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-78409 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libblkid1` | `2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-78410 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `liblastlog2-2` | `2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-76642 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `liblastlog2-2` | `2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-78408 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `liblastlog2-2` | `2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-78409 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `liblastlog2-2` | `2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-78410 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libmount1` | `2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-76642 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libmount1` | `2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-78408 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libmount1` | `2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-78409 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libmount1` | `2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-78410 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libncursesw6` | `6.5+20250216-2` | `Unfixed` | CVE-2025-69720 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libsmartcols1` | `2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-76642 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libsmartcols1` | `2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-78408 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libsmartcols1` | `2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-78409 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libsmartcols1` | `2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-78410 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libsqlite3-0` | `3.46.1-7+deb13u2` | `Unfixed` | CVE-2026-119373 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libsqlite3-0` | `3.46.1-7+deb13u2` | `Unfixed` | CVE-2026-119374 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libsqlite3-0` | `3.46.1-7+deb13u2` | `Unfixed` | CVE-2026-119379 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libssl3t64` | `3.5.9-1~deb13u1` | `3.5.10-1~deb13u1` | CVE-2026-107494 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libssl3t64` | `3.5.9-1~deb13u1` | `3.5.10-1~deb13u1` | CVE-2026-124709 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libsystemd0` | `257.13-1~deb13u1` | `Unfixed` | CVE-2026-16742 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libtinfo6` | `6.5+20250216-2` | `Unfixed` | CVE-2025-69720 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libudev1` | `257.13-1~deb13u1` | `Unfixed` | CVE-2026-16742 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libuuid1` | `2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-76642 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libuuid1` | `2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-78408 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libuuid1` | `2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-78409 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libuuid1` | `2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-78410 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `libzstd1` | `1.5.7+dfsg-1` | `1.5.7+dfsg-1+deb13u1` | CVE-2026-124851 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `login` | `1:4.16.0-2+really2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-76642 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `login` | `1:4.16.0-2+really2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-78408 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `login` | `1:4.16.0-2+really2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-78409 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `login` | `1:4.16.0-2+really2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-78410 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `mount` | `2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-76642 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `mount` | `2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-78408 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `mount` | `2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-78409 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `mount` | `2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-78410 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `ncurses-base` | `6.5+20250216-2` | `Unfixed` | CVE-2025-69720 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `ncurses-bin` | `6.5+20250216-2` | `Unfixed` | CVE-2025-69720 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `openssl` | `3.5.9-1~deb13u1` | `3.5.10-1~deb13u1` | CVE-2026-107494 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `openssl` | `3.5.9-1~deb13u1` | `3.5.10-1~deb13u1` | CVE-2026-124709 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `openssl-provider-legacy` | `3.5.9-1~deb13u1` | `3.5.10-1~deb13u1` | CVE-2026-107494 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `openssl-provider-legacy` | `3.5.9-1~deb13u1` | `3.5.10-1~deb13u1` | CVE-2026-124709 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `perl-base` | `5.40.1-6+deb13u1` | `Unfixed` | CVE-2026-9538 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `util-linux` | `2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-76642 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `util-linux` | `2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-78408 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `util-linux` | `2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-78409 |
| python:3.12-slim | `infra/docker/ai-service.Dockerfile` | HIGH | `util-linux` | `2.41.5-0+deb13u1` | `Unfixed` | CVE-2026-78410 |
| redis:8-alpine | `docker-compose.yml` | HIGH | `busybox` | `1.37.0-r30` | `1.37.0-r31` | CVE-2026-140044 |
| redis:8-alpine | `docker-compose.yml` | HIGH | `busybox-binsh` | `1.37.0-r30` | `1.37.0-r31` | CVE-2026-140044 |
| redis:8-alpine | `docker-compose.yml` | HIGH | `ssl_client` | `1.37.0-r30` | `1.37.0-r31` | CVE-2026-140044 |
