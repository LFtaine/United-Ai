# Obtenir UnifiedAI.exe (sans taper de commande)

Je n'ai pas pu compiler l'.exe moi-même (mon environnement est Linux ; un .exe Windows se compile sous Windows).
Le dépôt contient une compilation automatique sur les serveurs Windows de GitHub :

1. Créez un compte gratuit sur github.com, puis un nouveau dépôt **privé** (bouton « New »).
2. Dézippez ce projet, puis glissez-déposez tout son contenu (y compris le dossier `.github`) dans le dépôt (« Add file » > « Upload files »). Validez (« Commit »).
3. Onglet **Actions** > « Build UNIFIED AI for Windows » > **Run workflow**. Attendez la fin (quelques minutes, pastille verte).
4. Ouvrez l'exécution terminée, section **Artifacts**, téléchargez `UnifiedAI-Windows`.
5. Dézippez, puis **double-cliquez sur `UnifiedAI.exe`** (gardez le dossier complet). Une fenêtre native s'ouvre ; pas de navigateur ni de console.

Notes : Windows SmartScreen peut avertir (exe non signé) : « Informations complémentaires » > « Exécuter quand même ». Les données sont dans `%APPDATA%\UnifiedAI` ; en cas d'échec au démarrage, voir `launcher.log` dans ce dossier. Windows 10/11 avec WebView2 requis (présent par défaut sur Windows 11).
Si l'étape 3 échoue, envoyez-moi le message d'erreur de l'onglet Actions : je corrigerai.
