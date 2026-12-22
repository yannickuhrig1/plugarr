# Politique de sécurité / Security Policy

## Versions prises en charge / Supported versions

PlugArr suit un développement actif sur une seule branche (`main`). Seule la dernière version publiée reçoit les correctifs de sécurité.

| Version | Prise en charge / Supported |
| --- | --- |
| `0.12.x` (dernière release) | Oui / Yes |
| `< 0.12.0` | Non / No |

## Signaler une vulnérabilité / Reporting a vulnerability

**Merci de ne pas ouvrir d'issue publique pour une faille de sécurité** (fuite de secret, contournement d'authentification, exposition de port, injection de commande, etc.).

Utilisez de préférence le signalement privé GitHub (**Security → Report a vulnerability** sur le dépôt `yannickuhrig1/plugarr`), si activé, ou contactez directement le mainteneur avant toute divulgation publique.

Indiquez si possible :
- la version de PlugArr (`plugarr --version`) et le mode d'exécution (CLI, assistant web, TUI, console, conteneur, SSH) ;
- les étapes de reproduction minimales (sans aucun secret, jeton ou clé privée réel) ;
- l'impact estimé.

---

**Please do not open a public issue for a security vulnerability** (secret leak, authentication bypass, port exposure, command injection, etc.).

Please use GitHub's private vulnerability reporting (**Security → Report a vulnerability** on `yannickuhrig1/plugarr`), if enabled, or contact the maintainer directly before any public disclosure.

When possible, include:
- the PlugArr version (`plugarr --version`) and runtime mode (CLI, web wizard, TUI, console, container, SSH);
- minimal reproduction steps (without any real secrets, tokens, or private keys);
- estimated impact.
