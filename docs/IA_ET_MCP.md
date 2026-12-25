# Assistant IA intégré et serveur MCP dans PlugArr

PlugArr propose **trois modes complémentaires** pour diagnostiquer un plantage et
effectuer les opérations de maintenance Phase 2 en toute sécurité, à partir d'un
**cœur d'outils unique** (`src/plugarr/ai_tools.py`).

## 1. Les 3 modes d'utilisation

1. **Serveur MCP (`plugarr mcp`)** — Pilotez PlugArr depuis vos assistants IA
   existants :
   - **Claude Desktop** (Windows classique & MSIX, macOS, Linux)
   - **Claude Code** (`~/.claude.json`)
   - **Antigravity** (`~/.gemini/config/mcp_config.json`)
   - **ChatGPT Desktop / Codex** (`~/.codex/config.toml` — activez ensuite *Settings → MCP servers*, modes Work / Codex)
   - **ChatGPT Web / clients distants** via l'endpoint **Streamable HTTP `/mcp`** optionnel
   - **Clients DeepSeek compatibles MCP** (`dsh`, Cherry Studio, Open WebUI) via le bloc JSON copiable *(note : `chat.deepseek.com` ne supporte pas MCP)*
2. **Assistant IA intégré dans l'interface web** — Branchez votre propre clé API
   (**DeepSeek, OpenAI/ChatGPT, Claude, Gemini, OpenRouter**) ou un serveur local
   gratuit (**Ollama**, **LM Studio**) directement dans PlugArr Administration,
   la console `plugarr serve`, la page `plugarr veille` (lecture seule) et les
   écrans d'erreur de l'assistant web.
   - Stockage sécurisé de la clé : **Windows DPAPI** (`b"PlugArr/coffre-ia/1"`),
     **Trousseau macOS** (`/usr/bin/security`), **Linux `secret-tool`**
     (`libsecret`), variable d'environnement `PLUGARR_AI_API_KEY`, ou mémoire vive
     de session uniquement (jamais en clair sur disque).
3. **Fallback universel gratuit (« Copier le diagnostic caviardé »)** — Aucune
   clé API ni MCP requis : génère un résumé Markdown doublement caviardé à
   coller dans `chat.deepseek.com`, une application mobile ou une issue GitHub.

## 2. Commandes CLI MCP

```bash
# Lancer le serveur MCP stdio (mode complet ou lecture seule)
plugarr mcp [--project-dir /chemin/stack] [--read-only]

# Voir les clients détectés et leur état
plugarr mcp status

# Connecter PlugArr aux assistants détectés (sauvegarde .bak automatique)
plugarr mcp install --detected
plugarr mcp install --client claude|claude_code|antigravity|chatgpt|all

# Déconnecter proprement
plugarr mcp uninstall --all
```

> **Note Windows** : les configurations MCP pointent toujours vers **`plugarr.exe`**
> (`console=True`), jamais vers `plugarr-admin.exe` (`console=False`).
> Sous Linux (`.deb`), `/usr/bin/plugarr mcp` fonctionne directement depuis
> `/opt/plugarr/` sans Python système.

## 3. Endpoint distant Streamable HTTP `/mcp` (Docker / NAS / VPS)

L'endpoint `/mcp` est **désactivé par défaut**. Activez-le explicitement via
`--enable-mcp` (sur `plugarr serve` ou `plugarr veille`) ou depuis le panneau
*Connecter mes assistants IA (MCP)* de la console d'administration :

```bash
plugarr serve --project-dir /chemin/stack --enable-mcp
plugarr veille --project-dir /chemin/stack --enable-mcp   # lecture seule forcée
```

- **Authentification dédiée** : en-tête `Authorization: Bearer <jeton>` validé
  contre `PLUGARR_MCP_TOKEN` ou l'empreinte SHA-256 `mcp_token_hash` dans
  `stack.yml` (le mot de passe admin n'est **jamais** accepté comme Bearer).
- **Protection anti-DNS rebinding** : validation de l'en-tête `Origin` en écoute
  locale.
- **Mode stateless** : requêtes `POST /mcp` (`application/json`) ; `GET /mcp` et
  `DELETE /mcp` répondent `405 Method Not Allowed`.
- **Accès HTTPS distant** : compatible avec la passerelle Caddy DNS-01 existante
  de PlugArr (ex. pour **ChatGPT Web → Plugins → Custom MCP server**).
- **Séparation `veille` / `admin`** : sur l'image Docker `veille` (sans client
  Docker), `/mcp` force `read_only=True`.

## 4. Modèle de sécurité

- **Double caviardage** sur toute sortie texte/log/erreur (`journal.caviarder`,
  masquage `Authorization: Bearer` et valeurs connues de `diagnostics._known_secrets`).
- **Bornes strictes** : max 200 lignes **et** 12 Ko pour les journaux, 16 Ko pour
  les réponses JSON structurées.
- **Confirmation en deux temps** : `plan_update` délivre un `confirmation_token`
  aléatoire à **usage unique** (TTL 5 min), lié à l'instance et à la liste exacte
  des services ; `apply_update` refuse toute exécution sans jeton valide.
- **Approbation humaine** : dans l'IA intégrée, tout outil d'écriture interrompt
  la boucle et affiche une carte **Confirmer / Annuler** avant exécution.
- **Actions destructrices interdites** : jamais `uninstall`, `restore`,
  `admin-password`, réinstallation `install` de zéro, ni réparation automatique
  d'un service adopté.
- Détails d'architecture : voir [docs/adr/0002-ai-mcp.md](adr/0002-ai-mcp.md).

## 5. Points à éprouver sur machines réelles (`TODO(verify)`)

- Absence de flash de fenêtre console sous Claude Desktop Windows lors du
  lancement de `plugarr.exe mcp`.
- Préfixe réel du paquet Windows Store MSIX de Claude Desktop (`Claude_*`).
- Installateur Inno Setup (`PlugArr-Setup.exe`) : tâche optionnelle `mcp`,
  désinstallation propre (`usUninstall`) et conservation des configs lors d'une
  mise à jour silencieuse (`/VERYSILENT ... /RELANCER=1`).
- Paquet `.deb` Linux (`amd64`) : vérification bout en bout de `/usr/bin/plugarr mcp`.
