# Security & Code Signing Policy / Politique de sécurité et de signature

## Reporting a vulnerability / Signaler une faille

Please report security vulnerabilities privately via [GitHub Security Advisories](https://github.com/yannickuhrig1/plugarr/security/advisories/new) instead of opening a public issue.

Merci de signaler toute faille de sécurité en privé via les [alertes de sécurité GitHub](https://github.com/yannickuhrig1/plugarr/security/advisories/new) plutôt que dans une issue publique.

## Supported versions / Versions prises en charge

Only the latest published release on `main` receives security fixes.

Seule la dernière version publiée sur `main` reçoit des correctifs de sécurité.

---

## Code Signing Policy

Free code signing provided by [SignPath.io](https://about.signpath.io/), certificate by [SignPath Foundation](https://signpath.org/).

### Scope of signed binaries

The following artifacts produced exclusively from tagged commits on `main` via GitHub Actions (`.github/workflows/windows-exe.yml`) are eligible for code signing:

- `PlugArr-Setup-<version>.exe` (Windows Inno Setup installer)
- `PlugArr-Portable-<version>.exe` / `plugarr.exe` (Windows standalone CLI & wizard executable)
- `plugarr-admin.exe` (Windows desktop manager executable bundled inside the installer)

### Team roles and approvals

- **Committers and Reviewers**: [yannickuhrig1](https://github.com/yannickuhrig1)
- **Approvers**: [yannickuhrig1](https://github.com/yannickuhrig1)

All signed releases are built cleanly in GitHub Actions from verified source code on this public repository under the MIT license.

### Privacy Policy

PlugArr runs locally on the user's machine or private server. It collects **no telemetry**, **no analytics**, and **never transmits** credentials, API keys, VPN keys, or media data to the author or third parties. Outbound network requests occur only when explicitly initiated or configured by the user (e.g., pulling Docker images, querying GitHub Releases for updates, calling user-configured notification webhooks, or calling a user-configured AI provider).

### Politique de signature (FR)

Les exécutables Windows publiés depuis des tags officiels de `main` via GitHub Actions (`PlugArr-Setup-*.exe`, `PlugArr-Portable-*.exe`, `plugarr.exe`, `plugarr-admin.exe`) sont construits publiquement à partir du code source sous licence MIT. PlugArr fonctionne localement, ne collecte aucune télémétrie et ne transmet aucun secret ni donnée personnelle sans action explicite de l'utilisateur.
