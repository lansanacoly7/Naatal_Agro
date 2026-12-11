# 🤖 Module IA — Naatal Agro Engine

Ce répertoire héberge la configuration, les prompts de référence et les spécifications d'orchestration pour le moteur d'intelligence artificielle décisionnelle de Naatal Agro.

## Modèles Utilisés
1. **Groq (modèle défini par `GROQ_MODEL`, `qwen/qwen3.8-27b` par défaut)** : Conseil agronomique à faible latence. Le contexte de l'exploitant (cultures, activités, prix publics, alertes régionales) est fourni par des requêtes ORM cloisonnées par utilisateur ; l'IA ne génère ni n'exécute aucun SQL.
2. **Google Gemini (modèle défini par `GEMINI_MODEL`, `gemini-3.8-flash` par défaut)** : Diagnostic visuel multimodal (maladies des feuilles, ravageurs, carences) et fallback d'analyse agronomique.

## Prompts de Référence
- `prompts/farming_advice.txt` : Directives agronomiques contextualisées aux sols, climats et calendriers culturaux du Sénégal.
- `prompts/disease_detection.txt` : Guide d'identification phytosanitaire et préconisations de traitements locaux (naturels et conventionnels).
- `prompts/market_prediction.txt` : Analyse prédictive des tendances de prix et aide à la décision de vente/stockage.
