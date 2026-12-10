# Git hooks

Copies versionnées des hooks locaux (git ne versionne pas `.git/hooks/`).

## post-commit

Après chaque commit, met à jour `<span id="commit-date">`, `<span id="commit-message">`
et `<span id="build-version">` dans les pages qui les contiennent
(`*/how-time2crack-works.html`, `index.html`), puis les ajoute au commit (amend).

Garde-fous : pas de boucle sur son propre amend, pages avec modifications en cours
ignorées, rien pendant un rebase / merge / cherry-pick.

## Installation

```bash
cp scripts/hooks/post-commit .git/hooks/post-commit
chmod +x .git/hooks/post-commit
```

## pre-push

Avant chaque push, vérifie que les `<lastmod>` de `sitemap.xml` sont à jour pour
les pages `.html` modifiées par les commits poussés (ceux qui ne sont encore sur
aucune branche du remote), avec `scripts/seo/sitemap_lastmod.py --ref <commit>`.
Si une date est périmée, le push est bloqué et le hook indique la commande à lancer :

```bash
python3 -I scripts/seo/sitemap_lastmod.py
git commit -m 'chore(seo): update sitemap lastmod' sitemap.xml
```

Seuls les changements de contenu comptent (titre, description, texte visible, liens,
éléments en `display:none`) : la bannière réécrite par `post-commit` ne déclenche rien.
Le hook ne fait rien si le commit poussé n'a pas le script (autres historiques) ;
une erreur du script lui-même affiche un avertissement sans bloquer.
Contournement ponctuel : `git push --no-verify`.

```bash
cp scripts/hooks/pre-push .git/hooks/pre-push
chmod +x .git/hooks/pre-push
```

Les worktrees partagent le dossier `.git/hooks` du dépôt principal : une seule
installation suffit.
