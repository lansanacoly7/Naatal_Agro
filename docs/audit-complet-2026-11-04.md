# Audit complet de Naatal Agro — 4 novembre 2026

Rédigé pour : le lead technique. Menée par : Claude, seul (aucun sous-agent). Tout ce qui est marqué **[vérifié]** a été exécuté ou lu dans le code ; tout ce qui est marqué **[à confirmer]** est une déduction à valider.

**Périmètre** : backend Django (≈ 21 000 lignes), application mobile Flutter (≈ 41 000 lignes, 145 fichiers), infrastructure (Docker, nginx, CI), données, branche `pathe_fall`. Le dossier `web/` n'a pas été modifié (consigne), seulement listé.

**Méthode** : contrôles Django (`check`, `check --deploy`, migrations), suite de tests backend complète, analyse et tests Flutter, recherche de motifs à risque dans le code (secrets, droits, erreurs avalées, code mort), mesure des temps de réponse de 11 points d'accès, lecture ciblée des vues d'authentification, d'IA, de finances et de stock, état des données dans la base, lecture de l'infra.

---

## 1. Verdict

Le cœur est **solide** (isolation des comptes, IA qui demande confirmation avant d'agir, secrets hors du dépôt, performances correctes). Mais **le projet n'est pas livrable en production aujourd'hui**, et la démo comporte des risques :

1. La **suite de tests est rouge** (11 échecs sur 779) depuis les commits du 3 novembre.
2. L'**authentification n'a aucune preuve de possession du téléphone** et la **limitation d'essais est contournable** (production).
3. L'**application mobile ne peut pas joindre un serveur** sans réglage de compilation, et la version « release » est signée avec une clé de test.
4. **75 % des prix sont générés**, les relevés officiels ont 81 jours, et un **modèle de trafic inventé** s'affiche comme un état réel de la route.

---

## 2. Problèmes critiques (bloquants)

### C1 — Les tests backend sont rouges sur la branche courante [vérifié]
- Suite complète : **779 tests, 10 échecs + 1 erreur**. Les mêmes tests (96 dans `ai_assistant` et `markets`) **passaient tous** sur le commit `16bf056` (30 octobre).
- Causes identifiées : (a) la fiche **fonio** existe maintenant, donc des tests qui l'utilisent comme « culture inconnue » échouent (`test_knowledge`, `test_answers`) ; (b) le test `test_dakar_rush_hour_traffic…` **dépend de l'heure réelle** (il échoue hors heures de pointe : 15 min au lieu de 25) ; (c) `test_prompt_safety` (limite quotidienne, panne totale, contexte du client) échoue pour une cause non élucidée, sans lien avec les clés d'API (testé avec clés vidées).
- Impact : la CI échouera ; impossible de savoir si une régression réelle se cache parmi ces échecs.
- Correction : mettre les tests à jour (fonio), figer l'heure dans le test de trafic, enquêter sur `test_prompt_safety`. **Avant toute fusion.**

### C2 — Aucune preuve de possession du numéro de téléphone [vérifié]
- `OTP_REQUIRED_FOR_REGISTER` vaut `False` par défaut et le garde-fou de production ne le rend pas obligatoire : **n'importe qui peut créer un compte avec le numéro de quelqu'un d'autre**.
- Il n'y a **aucune passerelle SMS** : la réponse « Code de vérification envoyé avec succès par SMS » est **fausse** en production (le code n'est envoyé à personne).
- Conséquence : en production, **le mot de passe oublié ne peut pas fonctionner** (aucun SMS), et la réponse mensongère trompe l'utilisateur.
- Correction : brancher une passerelle SMS (Orange, Africa's Talking, Twilio…), rendre l'OTP obligatoire, et changer le message tant que rien n'est envoyé.

### C3 — La limitation du nombre d'essais est contournable [vérifié par lecture]
- `NUM_PROXIES` n'est pas défini côté Django alors que nginx **ajoute** l'adresse du client à `X-Forwarded-For` : un client peut fabriquer cet en-tête, et chaque valeur est comptée comme un visiteur différent. La limite de 10 essais par minute (connexion, code, mot de passe) devient inopérante.
- Le code OTP n'a que **4 chiffres** (9 000 possibilités), 5 essais par code, et **redemander un code remet le compteur à zéro**.
- Impact : prise de contrôle d'un compte par force brute, une fois un SMS réel branché.
- Correction : `NUM_PROXIES = 1`, code à 6 chiffres, blocage cumulé par numéro (pas seulement par adresse), délai entre deux envois.

### C4 — L'application mobile n'est pas livrable en l'état [vérifié]
- L'adresse du serveur par défaut est celle de l'**émulateur** (`10.0.2.2:8000`, en http). Un téléphone qui installe l'application ne joint **aucun serveur** sans `--dart-define=API_BASE_URL=…` à la compilation.
- La version « release » Android est **signée avec la clé de débogage** (`build.gradle`) : refusée par le Play Store.
- Pas de `google-services.json` ni de `firebase_messaging` : **aucune notification push** n'est possible (le README l'admet, mais cite aussi « Notifications : FCM » dans la pile).

### C5 — Données non fiables affichées comme réelles [vérifié]
- **75 % des prix sont générés** (17 143 sur 22 853), sans mention dans l'application (décision prise le 31 octobre).
- Les relevés officiels s'arrêtent au **15 août** (81 jours) ; les prix générés au **24 octobre** : **rien ne les rafraîchit automatiquement** (commandes à lancer à la main).
- **17 produits sur 35** n'ont aucun prix officiel ; **11 marchés** n'ont aucun relevé officiel.
- Le **modèle de trafic** (`apps/markets/traffic.py`, commit du 3 novembre) applique des coefficients inventés selon l'heure ; l'écran affiche « Trafic fluide / chargé » comme un état réel alors qu'**aucune donnée de circulation réelle** n'est utilisée.
- Les **35 fiches cultures** sont en partie rédigées par nous, sans fiche officielle : à étiqueter honnêtement (décision en cours).

---

## 3. Problèmes élevés

| # | Constat | Preuve | Impact | Correction |
|---|---|---|---|---|
| E1 | **Doublons dus à la file hors ligne** : un POST qui dépasse 15 s est mis en file puis rejoué, alors que le serveur l'avait peut-être traité. Aucune clé d'idempotence. La file est stockée **en clair** dans `SharedPreferences`. | `api_client.dart` (timeout 15 s), `sync_service.dart` | Ventes, récoltes, dépenses en double | Clé d'idempotence par requête ; ne pas mettre en file un timeout de réception ; durée de vie limitée |
| E2 | **Texte réduit à 90 %** pour toute l'application, en contradiction avec la réglage de taille du téléphone. 65 tailles de police inférieures à 12 px. | `main.dart:145` | Public peu lettré et âgé : texte encore plus petit | Retirer le facteur 0,9 ; plancher de 14 px |
| E3 | **Mode sombre incohérent** : ≈ 700 couleurs écrites en dur (484 dans `features/`, 90 dans `screens/`, 92 dans `ui/`) au lieu des couleurs du thème. | recherche `Colors.*` | Textes illisibles ou fonds clairs en mode sombre | Migrer vers les couleurs du thème, fichier par fichier |
| E4 | **Code mort et doublons** : 8 fichiers jamais importés (4 005 lignes) ; deux générations d'écrans en parallèle (`features/` et `screens/`) pour les cultures, le détail d'une culture, l'accueil ; fichiers de 1 721, 1 374, 1 368 lignes. | script d'imports | Corrections faites au mauvais endroit, bugs en double | Supprimer les 8 fichiers (liste en annexe), unifier les écrans |
| E5 | **Voix en direct coûteuse** : chaque morceau (toutes les 2 s) réécrit **tout** l'audio déjà reçu (jusqu'à 1,9 Mo) dans le cache. Avec `CACHE_BACKEND=db` (réglage de production), c'est un écrit de plus en plus gros à chaque morceau ; avec un cache par processus et 3 workers, la session se perd. | `voice.py:183-187` | Base saturée, voix coupée en production | Stocker chaque morceau séparément ou en fichier temporaire |
| E6 | **Serveur sous-dimensionné pour l'IA** : 3 workers gunicorn synchrones, `timeout 60`, alors qu'un appel IA peut durer **40 s**. Trois demandes IA simultanées **bloquent tout le serveur**. | `docker-compose.yml`, `base.py` | Application figée dès 3 utilisateurs de l'assistant | Workers avec threads (gthread), file de tâches pour l'IA |
| E7 | **Stock et ventes** : la quantité est lue puis réécrite sans verrou (deux ventes simultanées perdent une écriture). **Modifier une vente** ne remet à jour ni le stock ni la transaction (pas de `perform_update`). | `finances/views.py` | Stock et comptes faux | `select_for_update`, gérer la modification |
| E8 | **Énumération de comptes** : l'inscription dit « numéro déjà associé » et le mot de passe oublié répond 404 « aucun compte ». | `users/views.py:70,325` | On peut savoir qui est inscrit | Réponse identique dans les deux cas |
| E9 | **Aucune alerte ni supervision** : pas de Sentry/monitoring ; `backup_db.sh` existe mais **n'est planifié nulle part** et n'envoie rien hors du serveur. | `scripts/`, compose | Panne ou perte de données non vues | Planifier la sauvegarde, copie externe, alerte |

---

## 4. Problèmes moyens

- **M1 Météo** : la saisie « Dakar » ou « Thiès » renvoie une erreur 409 « plusieurs lieux portent ce nom » (Dakar, Dakhar…). La capitale oblige à choisir [vérifié]. Donner la priorité à la correspondance exacte.
- **M2 Poids des fiches** : la liste des fiches renvoie **126 Ko** à chaque chargement (35 fiches complètes) [vérifié]. Séparer liste et détail, mettre en cache.
- **M3 Erreurs avalées** : 10 `catch (_) {}` vides dans l'application ; 37 `debugPrint` dans le code livré ; 2 `except Exception: pass` côté serveur (`agriculture/serializers.py:62`, `markets/models.py:56`).
- **M4 Jeton d'accès de 24 h** (`SIMPLE_JWT`) : trop long ; viser 30 à 60 minutes avec renouvellement.
- **M5 Dépendances lourdes** : `firebase_admin` apporte Firestore et Storage non utilisés (image Docker plus lourde).
- **M6 CORS et hôtes par défaut** du compose : origines `http://localhost…` autorisées ; `ALLOWED_HOSTS` contient `localhost`. Sans risque en dev, à resserrer en production.
- **M7 Recherches de prix** : `product_name__icontains` sans index sur 23 000 lignes qui grossiront chaque mois ; `overview` d'un marché : 379 ms, 7 requêtes.
- **M8 Code OTP stocké en clair** et affiché dans `__str__` : stocker une empreinte.
- **M9 Branches** : `main` est en retard d'un commit (conflit de README connu), `test` a 2 commits non poussés, 5 branches divergentes (`pathe_fall`, `dev-lansanacoli`, `refonte/design-apple`, `sauvegarde/…`, `test`) : risque de perdre du travail.

---

## 5. Problèmes faibles

- `check --deploy` : seul avertissement `W021` (HSTS preload), sans conséquence.
- Version `1.0.0+1`, jamais incrémentée.
- Descriptions de permissions Android (`CAMERA`, `RECORD_AUDIO`, `RECEIVE_BOOT_COMPLETED`) à vérifier : à demander seulement au moment utile.
- Une partie des 65 petites polices est dans des fichiers en code mort.

---

## 6. La branche de Pathé (`pathe_fall`)

Décision du lead : **garder** le verrou de récolte (bouton grisé ; au toucher, un avertissement explique que la culture n'est pas mûre), reprendre le cache et la lecture robuste, **refuser** `proxy.py`, les fausses notifications de bienvenue, la création automatique de cultures à l'inscription et les routes d'alias.

Fait dans le projet (non commité) :
- Repris : vidage du cache des cultures après ajout/modification/suppression/récolte ; lecture robuste des données serveur ; compteur de notifications du tableau de bord ; notification à la création et à la récolte ; `.gitignore` (`cloudflared.exe`, `backend/media/`).
- Ajouté : fenêtre « Pas encore mûre » (nouvelle fonction `showHarvestLockedNotice`), bouton grisé mais cliquable sur les deux écrans de détail.
- Corrigé : les erreurs de notification sont maintenant **journalisées** au lieu d'être avalées.
- **Non appliqué côté serveur** : le serveur accepte encore une récolte avant maturité (le verrou est visuel). À décider : l'imposer aussi côté API.
- `proxy.py` : d'après la lecture du code, un chemin avec `..` peut servir des fichiers hors du dossier web (dont `backend/.env`), et le proxy écoute sur toutes les interfaces. **À ne jamais déployer.**

---

## 6 bis. Résultats de l'application mobile [vérifié]

- **Analyse statique complète** : 1 seule remarque mineure (`guides_screens.dart:1100`, composition de texte), 0 erreur, 0 avertissement. Code propre sur ce plan.
- **Tests mobile** : la dernière exécution complète (2 novembre, avant les derniers changements de Pathé et du verrou de récolte) donnait **248 tests réussis**. Une nouvelle exécution complète était en cours à la rédaction ; elle n'a pas fini et **n'est pas comptée ici**.

## 7. Ce qui marche bien [vérifié]

- **Isolation des comptes** : toutes les vues filtrent par utilisateur (cultures, finances, stocks, notifications, conversations IA) ; test dédié.
- **IA prudente** : l'assistant propose, l'utilisateur confirme (`ExecuteAIActionView`), limites de taille, quota quotidien (150), budget de temps (40 s), garde contre l'injection de consignes.
- **Secrets** : aucune clé dans l'historique git ; `.env` non suivi ; conteneur sans droits administrateur ; jetons stockés dans le coffre sécurisé du téléphone.
- **Sécurité de base** : liste noire des jetons de rafraîchissement, suppression de compte avec mot de passe, export des données, migrations à jour.
- **Performances** (une seule base de test) : 11 points d'accès mesurés, tous sous 400 ms, ≤ 10 requêtes SQL.
- **CI** : audit des dépendances, `check --deploy`, migrations, couverture, SonarQube.
- **README honnête** sur les limites (push, paiements, SMS).

---

## 8. Suggestions de fonctionnalités

### À ajouter (par priorité)
1. **Passerelle SMS réelle** (OTP, mot de passe oublié, rappels) — prérequis de la production.
2. **Relevé de prix par les utilisateurs** (date, marché, produit, prix), avec contrôle des valeurs aberrantes : seule source fiable pour les produits et marchés sans données officielles.
3. **Voix naturelle côté serveur** (ElevenLabs ou équivalent) et bouton « Écouter » sur toutes les fiches, l'assistant et le calendrier.
4. **Alertes de prix** (« la tomate dépasse 800 F à Thiès ») par notification.
5. **Partage WhatsApp** d'une fiche, d'un prix ou d'un bilan : le canal le plus utilisé.
6. **Mode hors ligne réel** pour la lecture (fiches, calendrier, derniers prix) avec cache daté.
7. **Notifications push** (FCM) pour les rappels et les alertes météo.
8. **Rentabilité par culture** (coûts saisis, ventes, marge) en images simples.
9. **Fiches en wolof et pulaar audio** (même courtes) et onboarding entièrement vocal.
10. **Petit back-office web** pour valider les relevés de prix et les fiches (l'existant `web/` est un prototype).

### À enlever ou simplifier
- Les **8 fichiers morts** et la **deuxième génération d'écrans** (E4).
- Le **modèle de trafic** tant qu'il n'est pas étiqueté « estimation » ou branché sur une vraie source.
- Les **prix générés** : à retirer ou à signaler pour toute autre démonstration que la soutenance.
- Les **routes d'alias** de Pathé et `/v1/models`.
- Le doublon **« Mes dates » / calendrier agricole** et les écrans d'analyse qui répètent le tableau de bord.
- Les écrans trop denses (`crop_detail_screen` : 1 721 lignes) : un écran = une décision.

---

## 9. Plan de correction conseillé

**Avant la soutenance** : C1 (tests verts), E2 (texte à 100 %), étiquetage honnête des fiches et du trafic, verrou de récolte (fait), nettoyage du code mort.
**Avant toute mise en production** : C2, C3, C4, E1, E5, E6, E9, M4.
**Ensuite** : E3, E7, E8, M1–M3, puis les fonctionnalités de la section 8.

## 10. Annexe — fichiers jamais importés (code mort)

`features/agriculture/presentation/screens/crops_list_screen.dart` (1 368), `screens/home/home_screen.dart` (776), `features/inventory/presentation/screens/inventory_management_screen.dart` (480), `features/agriculture/presentation/screens/guide_detail_screen.dart` (433), `features/finances/presentation/screens/financial_performance_screen.dart` (360), `features/agriculture/presentation/screens/guides_list_screen.dart` (351), `core/widgets/animated_weather_icon.dart` (190), `core/widgets/offline_banner.dart` (47).
