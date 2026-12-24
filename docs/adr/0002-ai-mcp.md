# ADR 0002 — Serveur MCP et coeur d'outils IA unifie

Statut : **propose** (PR 1/4)

## Contexte

PlugArr doit permettre a ses utilisateurs de diagnostiquer un plantage et
d'effectuer des operations de maintenance Phase 2 depuis leurs assistants IA
existants (**Claude Desktop / Claude Code, Antigravity, ChatGPT Desktop & Web,
clients DeepSeek compatibles MCP**) ou depuis un futur assistant IA embarque
dans l'application.

Deux contraintes non negociables issues du depot s'imposent :

1. **Zero nouvelle dependance dans `pyproject.toml`** : les binaires autonomes
   (`PlugArr-Setup.exe`, `plugarr.exe`, `.deb` Linux, Docker `amd64`/`arm64`)
   ne doivent pas grossir inutilement.
2. **Separation stricte `core` / interfaces** : aucune logique metier ni de
   securite ne doit vivre dans Typer, Textual ou les serveurs HTTP.

## Decision

1. **Catalogue d'outils unique (`src/plugarr/ai_tools.py`)**
   - Un seul registre decrit chaque outil (`name`, `description`,
     `input_schema`, `read_only`, `destructive`, `idempotent`,
     `requires_docker`) et son executeur structure retournant du JSON assaini.
   - Les descriptions et schemas JSON destines au LLM restent en **anglais
     technique fixe** pour maximiser la fiabilite des appels d'outils et eviter
     de gonfler `traductions.py` ; les messages destines a l'utilisateur final
     passent par `i18n.t(...)`.
   - En V1, `list_instances` expose les installations locales
     (`registre.dossier()` / `installations.yml`) et les metadonnees des
     installations distantes (`distantes.yml`, lecture seule, sans secret).
     **Tous les autres outils ciblent exclusivement des instances locales.**

2. **Serveur MCP `stdio` pur stdlib (`src/plugarr/mcp_server.py`)**
   - Implementation JSON-RPC 2.0 en stdlib Python pure, conforme a la revision
     MCP **`2025-03-26`** (`initialize`, `notifications/initialized`, `ping`,
     `tools/list` avec `annotations`, `tools/call`, `prompts/list`,
     `prompts/get`, `resources/list`).
   - Expose via `plugarr mcp [--project-dir <dir>] [--read-only]`.
   - La logique `MCPServer.handle_message(msg)` reste decouplee de `stdio` afin
     d'etre reutilisable telle quelle par le futur endpoint Streamable HTTP
     `/mcp` (PR 4).

3. **Matrice des outils (Phase 1 / Phase 2)**

   | Categorie | Outil | Effet / contraintes |
   |---|---|---|
   | Lecture seule | `list_instances` | Locales (`registre`) + metadonnees `distantes.yml` (sans execution SSH) |
   | Lecture seule | `get_status` | Etat/sante Docker via `admin.status_payload` |
   | Lecture seule | `get_veille` | Disques, debits, sortie VPN, conteneurs (`veille.payload`) |
   | Lecture seule | `run_doctor` | Constats/preuves/remediations (`admin.doctor_payload`), sortie bornee |
   | Lecture seule | `read_install_log` | `plugarr.log` (max 200 lignes **et** 12 Ko), double caviardage |
   | Lecture seule | `get_service_logs` | `docker compose logs --no-color` (liste fermee, max 200 lignes / 12 Ko), double caviardage |
   | Lecture seule | `check_connections` | Test de chaque liaison *arr (`connections.entries` + `test`) |
   | Lecture seule | `check_updates` | Versions d'images et de PlugArr (`admin.updates_payload`) |
   | Lecture seule | `plan_update` | `update_operation.plan` + emission d'un `confirmation_token` |
   | Lecture seule | `host_scan` | Inventaire Docker lecture seule (`discovery.scan`), cles masquees |
   | Lecture seule | `list_templates` | Profils TRaSH Recyclarr disponibles |
   | Lecture seule | `search_indexers` | Definitions Prowlarr de la stack, sans identifiants |
   | Action Phase 2 | `service_action` | `start` / `stop` / `restart` sur liste fermee (`admin.ACTIONS`, service configure) |
   | Action Phase 2 | `repair_connection` | Reparation bornee (`connections.repair`), refusee sur service `adopted`, suivie de verification |
   | Action Phase 2 | `rewire_stack` | Cablage idempotent (`Wirer`), n'ecrase jamais `stack.yml` |
   | Action Phase 2 | `create_backup` | Sauvegarde complete (`sauvegarde.sauvegarder`), sans toucher `DATA_ROOT` |
   | Action Phase 2 | `apply_update` | Exige un `confirmation_token` valide issu de `plan_update` |

4. **Modele de securite et de confirmation**
   - **Double caviardage obligatoire** sur toute sortie texte/log/erreur :
     `diagnostics.redact(journal.caviarder(texte), diagnostics._known_secrets(cfg))`.
   - **Bornes strictes** en lignes **et** en octets/caracteres (12 Ko pour les
     journaux, 16 Ko pour les reponses JSON structurees) afin de proteger le
     contexte LLM et les couts d'API.
   - **Confirmation en deux temps** pour les mises a jour : `plan_update` emet
     un `confirmation_token` aleatoire a **usage unique**, expire au bout de
     **5 minutes**, lie au chemin canonique de l'instance et a la liste exacte
     des services planifies. Le registre est protege par `threading.Lock` et
     vit en memoire du processus (un redemarrage invalide volontairement les
     jetons).
   - **Exclusions volontaires** : jamais d'outil `uninstall`, `restore`,
     `admin-password`, ni de reinstallation `install` de zero qui ecraserait
     une configuration existante (`reprise.py`).
   - **Verrou d'operation** : `ToolContext.operation_lock` permet aux serveurs
     HTTP multithreads (PR 2/4) de serialiser les outils mutants sous
     `maintenance.operation` sans bloquer les lectures ni les appels LLM.

5. **Separation Docker `veille` vs `admin` et multi-OS**
   - `read_only` est actif des que `--read-only` est passe **ou** lorsque le
     binaire Docker est absent (`runner.docker_binary() is None`, cas de
     l'image Docker `veille`).
   - En mode `read_only` (ou sans Docker), aucun outil mutant ni
     `get_service_logs` n'est expose dans `tools/list` ni executable via
     `tools/call`.
   - Les builds autonomes doivent declarer `plugarr.ai_tools` et
     `plugarr.mcp_server` dans `packaging/plugarr.spec` (`hiddenimports`).

## Consequences

- La PR 2 (`ai_vault.py`, `ai_client.py`, routes `/api/ai/*`), la PR 3
  (interface web grand public) et la PR 4 (`mcp_clients.py`, installateurs et
  endpoint Streamable HTTP `/mcp`) reutiliseront toutes exactement le meme
  registre `ai_tools.py` et ses garde-fous.
- Les tests de `ai_tools.py` et `mcp_server.py` tournent integralement sans
  Docker ni reseau.
