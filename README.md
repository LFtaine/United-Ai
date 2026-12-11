# UNIFIED AI — moteur central (étape 1)

**Utilisateur final : voir INSTALLATION.md (exe à double-cliquer).**
Développeur : `pip install -r requirements-dev.txt && python -m pytest`
Mode développeur : `python run.py` (navigateur) ; mode application : `launcher.py` (fenêtre native, pywebview)

## État honnête
| Fonction | Développée | Testée (mocks) | Testée en réel |
|---|---|---|---|
| Comptes (max 10/fournisseur), cooldown, budget | oui | oui | — |
| Clés via Credential Manager (keyring) | oui | non (Linux) | non |
| Routage par agent/tier/coût, failover | oui | oui | — |
| Orchestrateur, 9 agents, budget d'appels, vérif. croisée | oui | oui | non |
| Mémoire SQLite + recherche mots-clés FTS5 | oui | oui | — |
| Recherche sémantique locale (hachage lexical, pas un vrai modèle d'embeddings) + import texte en fragments | oui | oui | — |
| Token Optimizer v1 : tâche simple = 1 appel modèle économique, cache | oui | oui | — |
| Interface web locale (chat, comptes, dépenses, mémoire, import) | oui | serveur testé, JS non testé | non |
| Historique de conversations, projets, contexte compact (résumé + 4 derniers messages), résumé auto tous les 6 messages | oui | oui (API) | non |
| Mémoire : versions (update/historique), filtre par projet | oui | oui | — |
| Interface React/TypeScript (Vite) : typecheck + build OK, servie par l'API ; comportement navigateur non testé | oui | build seulement | non |
| Import PDF (texte) / DOCX / texte | oui | oui | — |
| NVIDIA (API hébergée compatible OpenAI) : connecteur + 10 comptes ; modèles Nemotron 3 Ultra (fort) / 3.5 Lightning (économique) | oui | mock/URL testés | non (clé requise) |
| Outils d'optimisation : compression de prompt, cache persistant (24 h), routage adaptatif (erreurs/latence), test des comptes, rapport + recommandations, amélioration de prompt (API) | oui | oui | non |
| Assistant guidé d'ajout de compte (ouvre la page de clé du fournisseur, colle, teste) | oui | endpoints testés, UI non testée dans un navigateur | non |
| API FastAPI locale avec jeton | oui | oui | — |
| Connecteurs Anthropic/OpenAI/Gemini (API) | oui | non | non (clés requises) |
## À faire
Vrais embeddings, résumés auto de documents, OCR des PDF scannés, enveloppe Tauri (non faite), installateur .exe (à compiler sous Windows), OAuth/abonnements (aucune API officielle grand public ; seules les clés API sont gérées), IDs de modèles à vérifier, prix à vérifier.

## Application de bureau
launcher.py : serveur local sur port libre + fenêtre native, jeton transmis automatiquement. Serveur et jeton testés ; la fenêtre native et le .exe ne sont PAS testés (compilation via GitHub Actions, voir INSTALLATION.md).

## Connexion par compte
Claude et Gemini : aucune connexion par abonnement autorisée pour une application tierce (clés API uniquement). ChatGPT : « Sign in with ChatGPT » existe officiellement mais n'est pas encore implémenté (éligibilité à vérifier).

## Mises à jour
L'application interroge les Releases GitHub du dépôt (doit être PUBLIC), télécharge UnifiedAI-Setup.exe, vérifie (hôte autorisé, en-tête exécutable, SHA-256 si fourni), puis l'installe en silence et se relance. L'exécutable n'est pas signé numériquement.
