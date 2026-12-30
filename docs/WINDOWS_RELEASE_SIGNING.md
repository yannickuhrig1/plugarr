# Distribution Windows : WinGet et Signature de code (SignPath Foundation)

PlugArr est déjà prêt pour **WinGet** (100 % gratuit) et pour la **signature de code open source gratuite** via **SignPath Foundation**.

---

## Option 1 — Publier sur WinGet (immédiat, 100 % gratuit)

### 1. Générer les 4 manifestes

Les manifestes sont générés automatiquement à chaque release GitHub dans l'artefact `winget-manifests` du workflow [winget.yml](../.github/workflows/winget.yml).

Vous pouvez aussi les générer en local :

```powershell
python scripts/generate_winget_manifests.py --version 0.23.5 --installer PlugArr-Setup-0.23.5.exe
```

Les fichiers générés dans `dist/winget/manifests/p/PlugArr/PlugArr/0.23.5/` sont conformes au schéma WinGet `1.9.0`.

### 2. Première soumission manuelle

WinGet exige que la **première** version d'un paquet soit soumise via une Pull Request sur [microsoft/winget-pkgs](https://github.com/microsoft/winget-pkgs) :

1. Forkez `microsoft/winget-pkgs`.
2. Copiez le dossier `manifests/p/PlugArr/PlugArr/<version>/` dans votre fork.
3. Validez avec `winget validate --manifest manifests\p\PlugArr\PlugArr\<version>`.
4. Ouvrez une Pull Request.

### 3. Automatiser toutes les releases suivantes

Une fois la première PR fusionnée :

1. Créez un Personal Access Token GitHub (classic) avec la portée `public_repo`.
2. Ajoutez-le dans **Settings → Secrets and variables → Actions** du dépôt PlugArr sous le nom `WINGET_TOKEN`.
3. À chaque nouvelle release GitHub, [winget.yml](../.github/workflows/winget.yml) ouvrira automatiquement la PR de mise à jour.

---

## Option 2 — Signature de code gratuite (SignPath Foundation)

Pour supprimer l'avertissement Windows SmartScreen gratuitement sur un projet open source (licence MIT) :

1. Déposez une demande sur [signpath.org](https://signpath.org/) en indiquant :
   - Dépôt : `https://github.com/yannickuhrig1/plugarr`
   - Politique de signature : `https://github.com/yannickuhrig1/plugarr/blob/main/SECURITY.md`
2. Une fois approuvé, créez un projet `plugarr` dans SignPath avec la politique `release-signing` et la configuration d'artefact `plugarr-windows`.
3. Ajoutez les secrets GitHub dans **Settings → Secrets and variables → Actions** :
   - `SIGNPATH_API_TOKEN`
   - `SIGNPATH_ORGANIZATION_ID`
   - `SIGNPATH_PROJECT_SLUG` (ex. `plugarr`)
4. Le workflow [windows-exe.yml](../.github/workflows/windows-exe.yml) signera automatiquement `PlugArr-Setup-*.exe` sur chaque tag `v*`. Tant que ces secrets ne sont pas définis, la publication non signée continue de fonctionner normalement.
