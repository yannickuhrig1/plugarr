/* Shared embedded AI assistant panel (vanilla JS, strict textContent DOM, CSP-safe). */
(() => {
  'use strict';

  const STRINGS = {
    fr: {
      title: 'Assistant IA PlugArr',
      settings: 'Réglages du fournisseur IA',
      provider: 'Fournisseur',
      model: 'Modèle (facultatif)',
      baseUrl: 'URL serveur (facultatif)',
      apiKey: 'Clé API',
      apiKeyPlaceholder: 'Collez votre clé API (jamais affichée après enregistrement)',
      apiKeyOptionalLocal: 'Facultatif pour un serveur local (Ollama / LM Studio)',
      fabLabel: 'Assistant IA',
      openOverlay: 'Ouvrir l’assistant IA en superposition',
      saveConfig: 'Enregistrer',
      clearKey: 'Effacer la clé',
      testConn: 'Tester la connexion',
      resetChat: 'Nouvelle conversation',
      copyBundle: 'Copier le diagnostic caviardé',
      copied: 'Diagnostic caviardé copié dans le presse-papiers.',
      copyFailed: 'Copie impossible : sélectionnez le texte manuellement.',
      send: 'Envoyer',
      close: 'Fermer',
      configured: 'Prêt',
      notConfigured: 'Clé requise',
      readOnlyBadge: 'Lecture seule',
      readOnlyNotice: 'Mode veille / lecture seule : seuls les diagnostics et consultations sont actifs. Les actions de modification sont désactivées.',
      mcpNote: 'Une clé API est distincte d’un abonnement web (Claude.ai, ChatGPT Plus). Si vous utilisez déjà Claude Desktop, ChatGPT Desktop ou Antigravity, vous pouvez connecter PlugArr gratuitement en MCP (`plugarr mcp`).',
      localDetected: 'Serveur local gratuit détecté :',
      useLocal: 'Utiliser',
      storageLabel: 'Stockage sécurisé :',
      placeholder: 'Décrivez votre panne ou demandez un contrôle de santé…',
      quickDoctor: 'Diagnostiquer ma stack',
      quickUpdates: 'Vérifier les mises à jour',
      quickLinks: 'Réparer les liens morts',
      quickCrash: 'Analyser le dernier plantage',
      promptDoctor: 'Diagnostique ma stack avec get_status, run_doctor et check_connections. Résume les causes réelles et propose les actions sûres.',
      promptUpdates: 'Vérifie les mises à jour avec check_updates et prépare un plan d’impact avec plan_update sans rien appliquer avant ma confirmation.',
      promptLinks: 'Vérifie les liaisons *arr avec check_connections et propose la réparation ciblée des liens morts (repair_connection).',
      promptCrash: 'Analyse le dernier plantage avec read_install_log, run_doctor et check_connections. Propose une réparation sûre (rewire_stack, repair_connection ou service_action).',
      approvalTitle: 'Confirmation requise avant action',
      confirm: 'Confirmer',
      cancel: 'Annuler',
      saved: 'Réglages enregistrés.',
      cleared: 'Clé API effacée.',
      testing: 'Test de connexion…',
      testOk: 'Connexion réussie :',
      thinking: 'Analyse en cours…',
      thinkingShort: 'Réflexion…',
      emptyHint: 'Astuce : utilisez un raccourci ci-dessus ou copiez le diagnostic caviardé pour n’importe quel chat web.',
      noKeyCopyHint: 'Aucune clé API nécessaire pour copier le diagnostic caviardé.',
      errGeneric: 'Impossible de joindre l’assistant IA.',
      diagWithAI: 'Diagnostiquer et réparer avec mon IA',
      storagePrefix: 'Coffre : ',
      mcpTitle: 'Connecter mes assistants IA (MCP)',
      mcpConnect: 'Connecter',
      mcpDisconnect: 'Déconnecter',
      mcpCopySnippet: 'Copier la config',
      mcpDetected: 'détecté',
      mcpConfigured: 'connecté',
      mcpRemoteEnable: 'Activer /mcp distant (Streamable HTTP)',
      mcpRemoteRotate: 'Générer / renouveler le jeton MCP',
      mcpRemoteTokenOnce: 'Jeton MCP (affiché une seule fois) :',
      mcpRemoteGuide: 'ChatGPT Web : Plugins → Custom MCP server, URL <hôte>/mcp avec en-tête Authorization: Bearer <jeton>.',
      mcpSnippetCopied: 'Configuration MCP copiée.',
    },
    en: {
      title: 'PlugArr AI Assistant',
      settings: 'AI provider settings',
      provider: 'Provider',
      model: 'Model (optional)',
      baseUrl: 'Server URL (optional)',
      apiKey: 'API key',
      apiKeyPlaceholder: 'Paste your API key (never shown again after saving)',
      apiKeyOptionalLocal: 'Optional for a local server (Ollama / LM Studio)',
      fabLabel: 'AI Assistant',
      openOverlay: 'Open AI assistant overlay',
      saveConfig: 'Save',
      clearKey: 'Clear key',
      testConn: 'Test connection',
      resetChat: 'New conversation',
      copyBundle: 'Copy redacted diagnostic',
      copied: 'Redacted diagnostic copied to clipboard.',
      copyFailed: 'Copy failed: please copy manually.',
      send: 'Send',
      close: 'Close',
      configured: 'Ready',
      notConfigured: 'Key required',
      readOnlyBadge: 'Read-only',
      readOnlyNotice: 'Monitor / read-only mode: only diagnostics and status checks are active. Mutating actions are disabled.',
      mcpNote: 'An API key is separate from a web subscription (Claude.ai, ChatGPT Plus). If you already use Claude Desktop, ChatGPT Desktop, or Antigravity, you can connect PlugArr for free via MCP (`plugarr mcp`).',
      localDetected: 'Free local server detected:',
      useLocal: 'Use',
      storageLabel: 'Secure storage:',
      placeholder: 'Describe the issue or ask for a health check…',
      quickDoctor: 'Diagnose my stack',
      quickUpdates: 'Check updates',
      quickLinks: 'Repair broken links',
      quickCrash: 'Analyze last crash',
      promptDoctor: 'Diagnose my stack using get_status, run_doctor, and check_connections. Summarize root causes and propose safe next steps.',
      promptUpdates: 'Check updates using check_updates and prepare an impact plan with plan_update without applying anything before my confirmation.',
      promptLinks: 'Check *arr connections using check_connections and propose targeted repairs (repair_connection) for broken links.',
      promptCrash: 'Analyze the last crash using read_install_log, run_doctor, and check_connections. Propose a safe recovery (rewire_stack, repair_connection, or service_action).',
      approvalTitle: 'Confirmation required before action',
      confirm: 'Confirm',
      cancel: 'Cancel',
      saved: 'Settings saved.',
      cleared: 'API key cleared.',
      testing: 'Testing connection…',
      testOk: 'Connection succeeded:',
      thinking: 'Analyzing…',
      thinkingShort: 'Thinking…',
      emptyHint: 'Tip: pick a quick action above or copy the redacted diagnostic for any web AI chat.',
      noKeyCopyHint: 'No API key required to copy the redacted diagnostic.',
      errGeneric: 'Could not reach the AI assistant.',
      diagWithAI: 'Diagnose and repair with my AI',
      storagePrefix: 'Vault: ',
      mcpTitle: 'Connect my AI assistants (MCP)',
      mcpConnect: 'Connect',
      mcpDisconnect: 'Disconnect',
      mcpCopySnippet: 'Copy config',
      mcpDetected: 'detected',
      mcpConfigured: 'connected',
      mcpRemoteEnable: 'Enable remote /mcp (Streamable HTTP)',
      mcpRemoteRotate: 'Generate / rotate MCP token',
      mcpRemoteTokenOnce: 'MCP token (shown once):',
      mcpRemoteGuide: 'ChatGPT Web: Plugins → Custom MCP server, URL <host>/mcp with header Authorization: Bearer <token>.',
      mcpSnippetCopied: 'MCP configuration copied.',
    },
  };

  function el(tag, attrs, ...children) {
    const node = document.createElement(tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (v === undefined || v === null || v === false) continue;
        if (k === 'text') node.textContent = String(v);
        else if (k === 'class') node.className = v;
        else if (k.startsWith('on') && typeof v === 'function') node.addEventListener(k.slice(2), v);
        else if (v === true) node.setAttribute(k, '');
        else node.setAttribute(k, String(v));
      }
    }
    for (const child of children) {
      if (child !== undefined && child !== null && child !== false) {
        node.append(typeof child === 'string' ? document.createTextNode(child) : child);
      }
    }
    return node;
  }

  let avatarSeq = 0;

  function svgEl(tag, attrs, ...children) {
    const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (v !== undefined && v !== null) node.setAttribute(k, String(v));
      }
    }
    for (const child of children) {
      if (child) node.append(child);
    }
    return node;
  }

  function createAgentAvatar(sizeClass) {
    const gradId = `pai-a-grad-${++avatarSeq}`;
    const grad = svgEl('linearGradient', { id: gradId, x1: '0', y1: '0', x2: '1', y2: '1' },
      svgEl('stop', { offset: '0%', 'stop-color': '#F79B45' }),
      svgEl('stop', { offset: '52%', 'stop-color': '#E4638A' }),
      svgEl('stop', { offset: '100%', 'stop-color': '#8B36C9' }),
    );
    const svg = svgEl('svg', { viewBox: '0 0 256 256', class: 'pai-a-svg', 'aria-hidden': 'true' },
      svgEl('defs', null, grad),
      svgEl('path', {
        fill: `url(#${gradId})`,
        d: 'M128 30 h26 l62 172 h-44 l-13-38 h-19 l-11-32 h19 L128 92 100 202 H56 Z',
      }),
      svgEl('g', { fill: 'none', stroke: `url(#${gradId})`, 'stroke-width': '13', 'stroke-linecap': 'round' },
        svgEl('path', { class: 'pai-a-arc', d: 'M74 178 C 104 150, 146 150, 172 122' }),
        svgEl('path', { class: 'pai-a-arc pai-a-arc-b', d: 'M182 152 C 152 180, 110 180, 84 208' }),
      ),
      svgEl('g', { fill: `url(#${gradId})` },
        svgEl('path', { d: 'M172 122 l30 -6 -12 26 z' }),
        svgEl('path', { d: 'M84 208 l-30 6 12 -26 z' }),
      ),
      svgEl('circle', { class: 'pai-a-spark', cx: '198', cy: '62', r: '11', fill: '#F79B45' }),
    );
    return el('span', { class: `pai-avatar ${sizeClass || ''}`.trim(), 'aria-hidden': 'true' },
      el('span', { class: 'pai-avatar-ring' }),
      svg,
    );
  }

  function langPack(explicit) {
    const raw = (explicit || document.documentElement.lang || 'fr').slice(0, 2).toLowerCase();
    return STRINGS[raw === 'en' ? 'en' : 'fr'];
  }

  async function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
    const ta = el('textarea', { class: 'pai-offscreen', value: text });
    ta.value = text;
    document.body.append(ta);
    ta.select();
    let ok = false;
    try { ok = document.execCommand('copy'); } catch (_) { ok = false; }
    ta.remove();
    return ok;
  }

  function mount(container, options = {}) {
    if (!container) return null;
    const T = langPack(options.lang);
    const getAuthHeaders = typeof options.authHeaders === 'function'
      ? options.authHeaders
      : () => ({});
    let state = {
      config: null,
      providersById: {},
      overlayOpen: false,
      thinking: false,
      conversationId: null,
      pendingAction: null,
      readOnly: Boolean(options.readOnly),
      busy: false,
    };
    let thinkingBubble = null;

    async function api(path, method = 'GET', payload = undefined) {
      const headers = Object.assign({}, getAuthHeaders());
      const init = { method, headers, credentials: 'same-origin' };
      if (payload !== undefined) {
        headers['Content-Type'] = 'application/json';
        init.body = JSON.stringify(payload);
      }
      const resp = await fetch(path, init);
      let data = {};
      try { data = await resp.json(); } catch (_) { data = {}; }
      if (!resp.ok) {
        throw new Error(data.error || T.errGeneric);
      }
      return data;
    }

    const overlayEnabled = options.overlay !== false && typeof options.onClose !== 'function';
    const panel = el('section', { class: 'pai-panel', 'aria-label': T.title });
    const statusBadge = el('span', { class: 'pai-badge', text: '…' });
    const roBadge = el('span', { class: 'pai-badge pai-badge-warn', text: T.readOnlyBadge, hidden: true });
    const headerButtons = el('div', { class: 'pai-row' });
    const copyBtn = el('button', { type: 'button', class: 'pai-btn', text: T.copyBundle });
    headerButtons.append(copyBtn);
    if (typeof options.onClose === 'function') {
      headerButtons.append(el('button', { type: 'button', class: 'pai-btn', text: T.close, onclick: options.onClose }));
    }
    const drawerCloseBtn = overlayEnabled
      ? el('button', { type: 'button', class: 'pai-btn', text: T.close, hidden: true })
      : null;
    if (drawerCloseBtn) {
      headerButtons.append(drawerCloseBtn);
    }
    const headerAvatar = createAgentAvatar('pai-avatar-sm');
    const header = el('div', { class: 'pai-header' },
      el('div', { class: 'pai-title-group' }, headerAvatar, el('h3', { class: 'pai-title', text: T.title }), statusBadge, roBadge),
      headerButtons,
    );

    const roNotice = el('p', { class: 'pai-note pai-note-ro', text: T.readOnlyNotice, hidden: true });
    const localBanner = el('div', { class: 'pai-note pai-note-local', hidden: true });
    const mcpNote = el('p', { class: 'pai-note', text: T.mcpNote });

    const providerSelect = el('select', { 'aria-label': T.provider });
    const modelInput = el('input', { type: 'text', 'aria-label': T.model, autocomplete: 'off', spellcheck: 'false' });
    const baseUrlInput = el('input', { type: 'text', 'aria-label': T.baseUrl, autocomplete: 'off', spellcheck: 'false' });
    const keyInput = el('input', {
      type: 'password',
      'aria-label': T.apiKey,
      placeholder: T.apiKeyPlaceholder,
      autocomplete: 'off',
      spellcheck: 'false',
    });
    const storageInfo = el('span', { class: 'pai-status' });
    const saveBtn = el('button', { type: 'button', class: 'pai-btn pai-btn-primary', text: T.saveConfig });
    const clearBtn = el('button', { type: 'button', class: 'pai-btn', text: T.clearKey });
    const testBtn = el('button', { type: 'button', class: 'pai-btn', text: T.testConn });

    const settings = el('details', { class: 'pai-settings' },
      el('summary', { text: T.settings }),
      el('div', { class: 'pai-form-grid' },
        el('label', { class: 'pai-field' }, el('span', { text: T.provider }), providerSelect),
        el('label', { class: 'pai-field' }, el('span', { text: T.model }), modelInput),
        el('label', { class: 'pai-field' }, el('span', { text: T.baseUrl }), baseUrlInput),
        el('label', { class: 'pai-field' }, el('span', { text: T.apiKey }), keyInput),
      ),
      el('div', { class: 'pai-row' }, saveBtn, clearBtn, testBtn, storageInfo),
    );

    const shortcuts = el('div', { class: 'pai-shortcuts' });
    const shortcutDefs = [
      ['quickDoctor', 'promptDoctor', false],
      ['quickUpdates', 'promptUpdates', false],
      ['quickLinks', 'promptLinks', true],
      ['quickCrash', 'promptCrash', false],
    ];
    const shortcutButtons = shortcutDefs.map(([labelKey, promptKey, mutatingHint]) => {
      const btn = el('button', {
        type: 'button',
        class: 'pai-btn',
        text: T[labelKey],
        onclick: () => sendMessage(T[promptKey]),
      });
      btn.dataset.mutating = mutatingHint ? '1' : '0';
      shortcuts.append(btn);
      return btn;
    });
    const resetBtn = el('button', { type: 'button', class: 'pai-btn', text: T.resetChat });
    shortcuts.append(resetBtn);

    const chatLog = el('div', { class: 'pai-chat-log', role: 'log', 'aria-live': 'polite' },
      el('div', { class: 'pai-msg pai-msg-assistant', text: T.emptyHint }),
    );
    const approvalBox = el('div', { class: 'pai-approval', hidden: true });
    const chatInput = el('input', {
      type: 'text',
      class: 'pai-input',
      placeholder: T.placeholder,
      'aria-label': T.placeholder,
    });
    const sendBtn = el('button', { type: 'button', class: 'pai-btn pai-btn-primary', text: T.send });
    const compose = el('div', { class: 'pai-compose' }, chatInput, sendBtn);
    const statusLine = el('p', { class: 'pai-status', role: 'status', text: T.noKeyCopyHint });
    const mcpBox = el('details', { class: 'pai-settings', hidden: true },
      el('summary', { text: T.mcpTitle }),
      el('div', { class: 'pai-row' }),
    );
    const mcpBody = el('div');
    mcpBox.append(mcpBody);

    panel.append(header, roNotice, localBanner, mcpNote, settings, mcpBox, shortcuts, chatLog, approvalBox, compose, statusLine);
    container.replaceChildren(panel);

    const fabSub = el('span', { class: 'pai-fab-sub' });
    const fabAvatar = overlayEnabled ? createAgentAvatar('pai-avatar-fab') : null;
    if (fabAvatar) {
      fabAvatar.append(el('span', { class: 'pai-fab-dot', 'aria-hidden': 'true' }));
    }
    const fab = overlayEnabled
      ? el('button', {
        type: 'button',
        class: 'pai-fab',
        hidden: true,
        'aria-haspopup': 'dialog',
        'aria-expanded': 'false',
        'aria-label': T.openOverlay,
      },
      fabAvatar,
      el('span', { class: 'pai-fab-text' },
        el('span', { class: 'pai-fab-title', text: T.fabLabel }),
        fabSub,
      ))
      : null;
    const drawer = overlayEnabled
      ? el('aside', { class: 'pai-drawer', role: 'dialog', 'aria-modal': 'true', 'aria-label': T.title })
      : null;
    const drawerBackdrop = overlayEnabled
      ? el('div', { class: 'pai-drawer-backdrop', hidden: true }, drawer)
      : null;

    function syncOverlayLauncher() {
      if (!overlayEnabled || !fab) return;
      const ready = Boolean(state.config && state.config.configured);
      fab.hidden = !ready || state.overlayOpen;
      const preset = state.config ? state.providersById[state.config.provider] : null;
      fabSub.textContent = state.thinking ? T.thinkingShort : (preset ? preset.label : '');
    }

    function showThinkingBubble() {
      if (thinkingBubble) return;
      thinkingBubble = el('div', { class: 'pai-msg pai-msg-assistant pai-msg-thinking', role: 'status' },
        createAgentAvatar('pai-avatar-xs is-thinking'),
        el('span', { text: T.thinking }),
      );
      chatLog.append(thinkingBubble);
      chatLog.scrollTop = chatLog.scrollHeight;
    }

    function hideThinkingBubble() {
      if (!thinkingBubble) return;
      thinkingBubble.remove();
      thinkingBubble = null;
    }

    function setThinking(active) {
      state.thinking = Boolean(active);
      panel.classList.toggle('is-thinking', state.thinking);
      headerAvatar.classList.toggle('is-thinking', state.thinking);
      if (fab) fab.classList.toggle('is-thinking', state.thinking);
      if (fabAvatar) fabAvatar.classList.toggle('is-thinking', state.thinking);
      syncOverlayLauncher();
    }

    function openOverlay() {
      if (!overlayEnabled || !drawerBackdrop || !drawer || !fab || state.overlayOpen) return;
      state.overlayOpen = true;
      drawer.append(panel);
      drawerBackdrop.hidden = false;
      if (drawerCloseBtn) drawerCloseBtn.hidden = false;
      if (state.config && state.config.configured) settings.open = false;
      fab.setAttribute('aria-expanded', 'true');
      syncOverlayLauncher();
      chatInput.focus();
    }

    function closeOverlay() {
      if (!overlayEnabled || !drawerBackdrop || !fab || !state.overlayOpen) return;
      state.overlayOpen = false;
      drawerBackdrop.hidden = true;
      if (drawerCloseBtn) drawerCloseBtn.hidden = true;
      container.append(panel);
      fab.setAttribute('aria-expanded', 'false');
      syncOverlayLauncher();
      if (!fab.hidden) fab.focus();
    }

    if (overlayEnabled && fab && drawerBackdrop) {
      document.body.append(fab, drawerBackdrop);
      fab.addEventListener('click', openOverlay);
      if (drawerCloseBtn) drawerCloseBtn.addEventListener('click', closeOverlay);
      drawerBackdrop.addEventListener('click', (ev) => {
        if (ev.target === drawerBackdrop) closeOverlay();
      });
      document.addEventListener('keydown', (ev) => {
        if (ev.key === 'Escape' && state.overlayOpen) closeOverlay();
      });
    }

    function applyProviderPreset(providerId, keepSavedForCurrent = false) {
      const preset = state.providersById[providerId];
      if (!preset) return;
      const useSaved = keepSavedForCurrent && state.config && state.config.provider === providerId;
      modelInput.value = useSaved
        ? (state.config.model || preset.default_model || '')
        : (preset.default_model || '');
      modelInput.placeholder = preset.default_model || '';
      baseUrlInput.value = useSaved
        ? (state.config.base_url || preset.base_url || '')
        : (preset.base_url || '');
      baseUrlInput.placeholder = preset.base_url || '';
      keyInput.placeholder = preset.requires_key === false ? T.apiKeyOptionalLocal : T.apiKeyPlaceholder;
    }

    providerSelect.addEventListener('change', () => {
      applyProviderPreset(providerSelect.value, true);
    });

    function setBusy(busy) {
      state.busy = busy;
      sendBtn.disabled = busy;
      saveBtn.disabled = busy;
      clearBtn.disabled = busy;
      testBtn.disabled = busy;
      for (const b of shortcutButtons) b.disabled = busy;
    }

    function appendMessage(kind, text, steps) {
      const msg = el('div', { class: 'pai-msg pai-msg-' + kind, text: text || '' });
      if (Array.isArray(steps) && steps.length) {
        const stepRow = el('div', { class: 'pai-steps' });
        for (const s of steps) {
          const mark = s.cancelled ? '⊘' : s.ok === false ? '×' : '✓';
          stepRow.append(el('span', { class: 'pai-step', text: `${mark} ${s.tool}` }));
        }
        msg.append(stepRow);
      }
      chatLog.append(msg);
      chatLog.scrollTop = chatLog.scrollHeight;
    }

    function renderApproval(pending) {
      state.pendingAction = pending || null;
      if (!pending || state.readOnly) {
        approvalBox.hidden = true;
        approvalBox.replaceChildren();
        return;
      }
      const confirmBtn = el('button', {
        type: 'button',
        class: pending.destructive ? 'pai-btn pai-btn-danger' : 'pai-btn pai-btn-primary',
        text: T.confirm,
        onclick: () => sendApproval(pending.approval_id, true),
      });
      const cancelBtn = el('button', {
        type: 'button',
        class: 'pai-btn',
        text: T.cancel,
        onclick: () => sendApproval(pending.approval_id, false),
      });
      approvalBox.replaceChildren(
        el('h4', { text: T.approvalTitle }),
        el('div', { text: `${pending.tool} — ${pending.impact || ''}` }),
        el('pre', { text: JSON.stringify(pending.arguments || {}, null, 2) }),
        el('div', { class: 'pai-row' }, confirmBtn, cancelBtn),
      );
      approvalBox.hidden = false;
      approvalBox.scrollIntoView({ block: 'nearest' });
    }

    function applyConfig(cfg) {
      state.config = cfg;
      state.readOnly = Boolean(cfg.read_only);
      roBadge.hidden = !state.readOnly;
      roNotice.hidden = !state.readOnly;
      statusBadge.textContent = cfg.configured ? T.configured : T.notConfigured;
      statusBadge.className = 'pai-badge ' + (cfg.configured ? 'pai-badge-ok' : 'pai-badge-warn');
      for (const b of shortcutButtons) {
        if (b.dataset.mutating === '1') {
          b.hidden = state.readOnly;
        }
      }
      const providers = cfg.providers || [];
      state.providersById = {};
      for (const p of providers) {
        state.providersById[p.id] = p;
      }
      providerSelect.replaceChildren(
        ...providers.map((p) => el('option', { value: p.id, text: p.label })),
      );
      providerSelect.value = cfg.provider || 'deepseek';
      applyProviderPreset(providerSelect.value, true);
      const storage = cfg.storage || {};
      storageInfo.textContent = storage.label ? T.storagePrefix + storage.label : '';
      if (!cfg.configured) settings.open = true;
      syncOverlayLauncher();

      const locals = cfg.local_servers || [];
      if (locals.length) {
        const first = locals[0];
        localBanner.replaceChildren(
          document.createTextNode(`${T.localDetected} ${first.label} `),
          el('button', {
            type: 'button',
            class: 'pai-btn',
            text: `${T.useLocal} ${first.label}`,
            onclick: async () => {
              providerSelect.value = first.id;
              baseUrlInput.value = first.base_url;
              if (first.models && first.models[0]) modelInput.value = first.models[0];
              await saveConfig();
            },
          }),
        );
        localBanner.hidden = false;
      } else {
        localBanner.hidden = true;
      }
    }

    async function loadConfig() {
      try {
        const cfg = await api('/api/ai/config');
        applyConfig(cfg);
      } catch (err) {
        statusLine.textContent = err.message || T.errGeneric;
      }
    }

    async function saveConfig(clearKey = false) {
      setBusy(true);
      try {
        const preset = state.providersById[providerSelect.value];
        const rawModel = modelInput.value.trim();
        const rawBaseUrl = baseUrlInput.value.trim();
        const body = {
          provider: providerSelect.value,
          model: preset && rawModel === preset.default_model ? '' : rawModel,
          base_url: preset && rawBaseUrl === preset.base_url ? '' : rawBaseUrl,
        };
        if (clearKey) {
          body.clear_key = true;
        } else if (keyInput.value.trim()) {
          body.api_key = keyInput.value.trim();
        }
        const cfg = await api('/api/ai/config', 'POST', body);
        keyInput.value = '';
        applyConfig(cfg);
        statusLine.textContent = clearKey ? T.cleared : T.saved;
      } catch (err) {
        statusLine.textContent = err.message || T.errGeneric;
      } finally {
        setBusy(false);
      }
    }

    async function testConnection() {
      setBusy(true);
      setThinking(true);
      statusLine.textContent = T.testing;
      try {
        const res = await api('/api/ai/test', 'POST', {});
        statusLine.textContent = `${T.testOk} ${res.provider} (${res.model})`;
      } catch (err) {
        statusLine.textContent = err.message || T.errGeneric;
      } finally {
        setThinking(false);
        setBusy(false);
      }
    }

    async function sendMessage(rawText) {
      const text = String(rawText || chatInput.value || '').trim();
      if (!text || state.busy) return;
      chatInput.value = '';
      appendMessage('user', text);
      renderApproval(null);
      setBusy(true);
      setThinking(true);
      showThinkingBubble();
      statusLine.textContent = T.thinking;
      try {
        const res = await api('/api/ai/chat', 'POST', {
          message: text,
          conversation_id: state.conversationId,
        });
        state.conversationId = res.conversation_id || state.conversationId;
        hideThinkingBubble();
        appendMessage('assistant', res.assistant || '', res.steps || []);
        renderApproval(res.pending_action);
        statusLine.textContent = '';
      } catch (err) {
        hideThinkingBubble();
        appendMessage('error', err.message || T.errGeneric);
        statusLine.textContent = err.message || T.errGeneric;
      } finally {
        hideThinkingBubble();
        setThinking(false);
        setBusy(false);
      }
    }

    async function sendApproval(approvalId, approved) {
      if (state.busy) return;
      setBusy(true);
      setThinking(true);
      showThinkingBubble();
      statusLine.textContent = T.thinking;
      try {
        const res = await api('/api/ai/approve', 'POST', {
          approval_id: approvalId,
          approved: Boolean(approved),
        });
        hideThinkingBubble();
        appendMessage('assistant', res.assistant || '', res.steps || []);
        renderApproval(res.pending_action);
        statusLine.textContent = '';
      } catch (err) {
        hideThinkingBubble();
        appendMessage('error', err.message || T.errGeneric);
        statusLine.textContent = err.message || T.errGeneric;
        renderApproval(null);
      } finally {
        hideThinkingBubble();
        setThinking(false);
        setBusy(false);
      }
    }

    async function copyDiagnosticBundle() {
      try {
        const data = await api('/api/ai/diagnostic-bundle');
        const ok = await copyText(data.markdown || '');
        statusLine.textContent = ok ? T.copied : T.copyFailed;
      } catch (err) {
        statusLine.textContent = err.message || T.errGeneric;
      }
    }

    saveBtn.addEventListener('click', () => saveConfig(false));
    clearBtn.addEventListener('click', () => saveConfig(true));
    testBtn.addEventListener('click', testConnection);
    sendBtn.addEventListener('click', () => sendMessage());
    chatInput.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter') { ev.preventDefault(); sendMessage(); }
    });
    copyBtn.addEventListener('click', copyDiagnosticBundle);
    resetBtn.addEventListener('click', async () => {
      try {
        await api('/api/ai/reset', 'POST', { conversation_id: state.conversationId });
      } catch (_) { /* ignore */ }
      state.conversationId = null;
      renderApproval(null);
      chatLog.replaceChildren(el('div', { class: 'pai-msg pai-msg-assistant', text: T.emptyHint }));
      statusLine.textContent = '';
    });

    async function loadMcpSection() {
      try {
        const res = await api('/api/mcp/clients');
        renderMcpClients(res.clients || []);
        return;
      } catch (_) { /* not gestionnaire */ }
      try {
        const cfg = await api('/api/mcp/config');
        renderMcpRemote(cfg);
      } catch (_) {
        mcpBox.hidden = true;
      }
    }

    function renderMcpClients(clients) {
      if (!clients.length) { mcpBox.hidden = true; return; }
      const list = el('div', { class: 'pai-form-grid' });
      for (const c of clients) {
        const tags = [];
        if (c.detected) tags.push(T.mcpDetected);
        if (c.configured) tags.push(T.mcpConfigured);
        const actions = el('div', { class: 'pai-row' });
        if (c.writable) {
          actions.append(el('button', {
            type: 'button',
            class: c.configured ? 'pai-btn' : 'pai-btn pai-btn-primary',
            text: c.configured ? T.mcpDisconnect : T.mcpConnect,
            onclick: async () => {
              try {
                await api(
                  c.configured ? '/api/mcp/clients/uninstall' : '/api/mcp/clients/install',
                  'POST',
                  { client: c.id },
                );
                await loadMcpSection();
              } catch (err) {
                statusLine.textContent = err.message || T.errGeneric;
              }
            },
          }));
        }
        actions.append(el('button', {
          type: 'button',
          class: 'pai-btn',
          text: T.mcpCopySnippet,
          onclick: async () => {
            const ok = await copyText(c.snippet || '');
            statusLine.textContent = ok ? T.mcpSnippetCopied : T.copyFailed;
          },
        }));
        const card = el('div', { class: 'pai-note' },
          el('strong', { text: c.label + (tags.length ? ' · ' + tags.join(', ') : '') }),
          c.note ? el('div', { text: c.note }) : null,
          actions,
        );
        list.append(card);
      }
      mcpBody.replaceChildren(list);
      mcpBox.hidden = false;
    }

    function renderMcpRemote(cfg) {
      const toggle = el('button', {
        type: 'button',
        class: cfg.enabled ? 'pai-btn' : 'pai-btn pai-btn-primary',
        text: cfg.enabled ? T.mcpDisconnect : T.mcpRemoteEnable,
        onclick: async () => {
          try {
            const updated = await api('/api/mcp/config', 'POST', { enabled: !cfg.enabled });
            renderMcpRemote(updated);
          } catch (err) {
            statusLine.textContent = err.message || T.errGeneric;
          }
        },
      });
      const rotate = el('button', {
        type: 'button',
        class: 'pai-btn',
        text: T.mcpRemoteRotate,
        onclick: async () => {
          try {
            const updated = await api('/api/mcp/config', 'POST', { rotate_token: true });
            renderMcpRemote(updated);
          } catch (err) {
            statusLine.textContent = err.message || T.errGeneric;
          }
        },
      });
      const children = [
        el('p', { class: 'pai-status', text: `${window.location.origin}${cfg.endpoint_path || '/mcp'}` }),
        el('div', { class: 'pai-row' }, toggle, rotate),
        el('p', { class: 'pai-status', text: T.mcpRemoteGuide }),
      ];
      if (cfg.token) {
        children.push(el('div', { class: 'pai-note pai-note-local' },
          el('strong', { text: T.mcpRemoteTokenOnce }),
          el('code', { text: ' ' + cfg.token }),
        ));
      }
      mcpBody.replaceChildren(...children);
      mcpBox.hidden = false;
    }

    loadConfig();
    loadMcpSection();
    return {
      refresh: loadConfig,
      copyDiagnosticBundle,
      openOverlay,
      closeOverlay,
      sendPrompt(promptText) {
        if (state.config && state.config.configured) {
          sendMessage(promptText);
        } else {
          chatInput.value = promptText;
          settings.open = true;
          chatInput.focus();
        }
      },
      strings: T,
    };
  }

  window.PlugArrAI = { mount, copyText, langPack };

  document.addEventListener('DOMContentLoaded', () => {
    for (const node of document.querySelectorAll('[data-plugarr-ai="auto"]')) {
      mount(node, {
        lang: node.getAttribute('data-lang') || undefined,
        readOnly: node.getAttribute('data-read-only') === 'true',
      });
    }
  });
})();
