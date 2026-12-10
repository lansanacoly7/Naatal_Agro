# Naatal Agro — Web « Grandes exploitations » et « Administration »

Cahier des charges pour l'agent qui réalise ce chantier. Rédigé le 9 décembre 2026.

## 1. Mission

Construire, **côté web**, deux espaces branchés sur le backend Django existant :

1. **Espace Grandes exploitations** : un tableau de bord très bien designé, qui sert de « pilote agricole » aux entreprises et aux experts.
2. **Espace Administration Naatal Agro** : pour l'équipe Naatal Agro, voir tout ce qui se passe dans l'application.

### Ce que le porteur du projet a demandé

- Voir ses **parcelles**.
- Obtenir des **rapports** et des **analyses très détaillés** sur l'exploitation.
- Connaître ses **employés** (nombre, détails).
- Gérer son **matériel** (tracteurs, outils).
- **Calculer ses bénéfices** : comme dans l'application mobile, mais en beaucoup mieux.
- Voir **beaucoup d'indicateurs utiles** à l'exploitation.
- Une **IA intégrée très performante** (obligatoire).
- Un **design de grande qualité**.
- Un espace **admin** pour suivre toute l'activité de l'application.

Les sections 4 à 7 sont des **propositions** pour répondre à cette demande. Elles peuvent être ajustées.

## 2. Contexte du projet

Naatal Agro est une application agricole pour le Sénégal, projet de fin de formation (ISEP). Une application, deux publics : les petits agriculteurs (mobile Flutter, images d'abord, peu de texte) et les grandes exploitations (web, analytique).

| Dossier | Contenu |
|---|---|
| `backend/` | Django 5.2 + DRF, authentification JWT (simplejwt), SQLite en développement |
| `mobile/` | Flutter. **Hors périmètre de ce chantier** |
| `web/` | React 18 + TypeScript + Vite 6, `lucide-react`, `axios`, `react-router-dom` |

### État actuel de `web/`

C'est une maquette : un seul fichier `src/App.tsx` (886 lignes) et `src/index.css`. Elle affiche des **chiffres inventés écrits en dur** (1 248 exploitants, 856 requêtes IA, prix de secours quand l'API échoue). **À remplacer entièrement**, ne rien réutiliser de ces données.

`vite.config.ts` : port 3001, proxy `/api` vers `http://127.0.0.1:8000`.

## 3. Règles impératives

1. **Aucune donnée inventée à l'écran.** Pas de chiffre en dur, pas de valeur de secours. Si une donnée manque, afficher un état vide clair avec l'action pour la saisir.
2. **Dire d'où viennent les chiffres.** `markets.Price.source` vaut `wfp` (relevé officiel) ou `generated` (estimation). La majorité des prix sont `generated` : les afficher comme « estimation ».
3. **Isolation des données** : une exploitation ne voit jamais les données d'une autre. Filtrer chaque requête par utilisateur et le couvrir par des tests.
4. **Ne pas casser le mobile** : les routes existantes gardent leur format.
5. **Git** : ne rien pousser sur GitHub. Ne commiter que sur demande. La branche courante est `test` et l'arbre de travail contient déjà beaucoup de modifications non commitées (images WebP, calendrier, récolte) : ne pas les annuler ni les écraser.
6. Interface en **français**, mots simples, montants en **FCFA**.
7. Ne pas travailler en dehors du dossier du projet.

## 4. Ce qui existe déjà côté backend

Routes sous `/api/` : `users`, `agriculture`, `markets`, `weather`, `ai`, `notifications`, `dashboard`, `inventory`, `finances`, `privacy`.

Connexion : `POST /api/users/auth/login/` avec `{"phone_number": "+221...", "password": "..."}`. Le numéro doit être au format international.

| Modèle | Champs utiles |
|---|---|
| `users.User` | `role` (`farmer` ou `admin`), `phone`, `location`, `is_staff` |
| `agriculture.Crop` | `name`, `crop_type`, `planting_date`, `expected_harvest_date`, `status`, `area_size` (ha), `location` |
| `agriculture.Harvest` | `crop`, `date`, `quantity`, `unit` |
| `agriculture.Activity` | `crop`, `activity_type`, `date`, `cost` (crée automatiquement une dépense) |
| `agriculture.PestReport` | `pest_name`, `location`, `date_reported` |
| `agriculture.KnowledgeProposal` | contenu en attente de validation (`status`) |
| `finances.Sale` | `crop`, `quantity_sold`, `price_per_unit`, `date`, `buyer` |
| `finances.Transaction` | `transaction_type` (`income`/`expense`), `amount`, `date`, `category`, `crop` |
| `inventory.StockItem`, `StockMovement` | stock et journal des mouvements |
| `markets.Market`, `Price`, `Product` | marchés et prix |
| `ai_assistant.AIConversation`, `AIInteraction` | conversations avec l'IA |
| `ai_assistant.LLMUsage` | appels aux modèles (jamais le texte échangé) |

**IA** : réutiliser `apps/ai_assistant/llm.py`, fonction `generate(request, user=None, budget=None)`, qui renvoie un `LLMResult` (`text`, `reason`) et ne lève pas d'exception. Les clés (Groq, Gemini) sont dans `backend/.env` et ne doivent jamais arriver dans le navigateur.

**Ce qui n'existe pas** : aucune notion d'exploitation, de parcelle, d'employé ni de matériel.

## 5. Backend à créer (proposition : app `apps/enterprise`)

### Modèles

- **Exploitation** : propriétaire (User), nom, région, surface totale.
- **Parcelle** : exploitation, nom, surface (ha), latitude, longitude, type de sol, irrigation, cultures liées (`Crop`).
- **Employé** : exploitation, nom, poste, téléphone, type de contrat, salaire (mensuel ou journalier), date d'embauche, actif, parcelle affectée.
- **Matériel** : exploitation, nom, type (tracteur, pompe, outil…), état, date et prix d'achat, prochaine maintenance, coûts d'entretien.

Les finances s'appuient sur `Transaction` et `Sale` : ne pas créer de seconde comptabilité. Décider comment la paie et l'entretien deviennent des dépenses sans double comptage (comme `Activity.sync_transaction`).

### API (`/api/enterprise/`)

- CRUD : exploitation, parcelles, employés, matériel.
- `overview/` : indicateurs, avec filtre de période.
- `reports/` : rapport sur une période, exportable (CSV et page imprimable en PDF).
- `ai/` : question à l'IA, avec en contexte les indicateurs calculés de **cette** exploitation uniquement.

### Indicateurs

- Chiffre d'affaires, dépenses, bénéfice net, marge ; évolution par mois ; comparaison avec la période précédente.
- Dépenses par catégorie.
- Par parcelle et par culture : coût, revenu, bénéfice par hectare, rendement par hectare.
- Effectif, masse salariale, coût de main-d'œuvre par hectare.
- Valeur du matériel, coûts d'entretien, maintenances à venir ou en retard.
- Stock : quantités, alertes.
- Récoltes prévues dans les 30 prochains jours.

Une division par zéro ou une donnée absente donne « non calculable », jamais `0`.

## 6. Espace Grandes exploitations (écrans)

| Écran | Contenu |
|---|---|
| Connexion | Même compte que le mobile ; création de l'exploitation à la première visite |
| Vue d'ensemble | Bénéfice, revenus, dépenses, surface, effectif ; courbes ; alertes à traiter |
| Parcelles | Carte (Leaflet + OpenStreetMap) et liste ; fiche par parcelle avec sa rentabilité |
| Cultures et récoltes | Avancement, dates prévues, rendements |
| Employés | Liste, ajout, modification, masse salariale |
| Matériel | Liste, état, calendrier de maintenance |
| Finances | Bénéfices détaillés, filtres, comparaison de périodes |
| Rapports | Choix de la période et des sections, aperçu, export |
| Assistant IA | Discussion sur les données de l'exploitation, avec questions suggérées |

L'IA cite les chiffres sur lesquels elle s'appuie et dit quand elle ne sait pas. Si le service d'IA est indisponible, afficher un message honnête, sans réponse fabriquée.

## 7. Espace Administration

Accès réservé à `is_staff` ou `role == 'admin'`, **vérifié côté serveur** (un agriculteur reçoit 403).

- **Vue d'ensemble** : utilisateurs (total, nouveaux, actifs), cultures, surface suivie, exploitations.
- **Utilisateurs** : recherche, fiche, activation et désactivation.
- **IA** : nombre d'appels, échecs, durée, par fournisseur (`LLMUsage`). Ne pas exposer le contenu des conversations.
- **Marchés et prix** : part `wfp` contre `generated`, date du dernier relevé officiel, marchés sans prix officiel.
- **Alertes ravageurs** : signalements par zone.
- **Contenus à valider** : `KnowledgeProposal` en attente.

## 8. Design

- Un vrai produit professionnel, pas un gabarit générique.
- Identité : vert profond `#0E4D25`, accent or `#D97706`. Logo dans `mobile/assets/images/`.
- Thème clair et sombre.
- Utilisable sur ordinateur et tablette, lisible sur téléphone.
- Graphiques clairs : titres, unités, légendes, valeurs au survol.
- Chaque écran gère le chargement, le vide et l'erreur.

## 9. Ordre de réalisation

1. Modèles, migrations, API et tests.
2. Données de démonstration : une commande à part, sur le modèle de `setup_demo` (refusée hors développement), avec la mention « compte de démonstration » visible à l'écran.
3. Socle web : connexion, navigation, thème.
4. Espace Grandes exploitations.
5. Assistant IA.
6. Espace Administration.

Montrer le résultat au porteur du projet après chaque étape.

## 10. Terminé quand

- [ ] `npm run build` passe sans erreur TypeScript.
- [ ] Les nouveaux tests backend passent, dont l'isolation entre deux exploitations et le 403 sur l'admin.
- [ ] Aucun chiffre en dur dans `web/src`.
- [ ] Un compte neuf voit des états vides corrects.
- [ ] Le compte de démonstration permet de parcourir tous les écrans.
- [ ] Chaque écran a été vérifié dans un navigateur, en clair et en sombre.

## 11. Pour lancer le projet

```
cd backend
python manage.py setup_demo
python manage.py runserver 127.0.0.1:8000

cd web
npm install
npm run dev        # http://localhost:3001
```

Compte de démonstration : `+221770000000` / `DemoSenegal2026#`.

Le port 8000 est parfois occupé par un autre programme sur cette machine : lancer alors sur 8001 et adapter le proxy dans `vite.config.ts`.

La suite de tests backend avait des échecs antérieurs à ce chantier (voir `docs/audit-complet-2026-11-04.md`) : relever l'état avant de commencer.
