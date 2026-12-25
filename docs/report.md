# Projet DevOps – Rapport final

**Binôme :** Ghada Ajmi & Eya Ajmi · **Projet :** Task API · **Cours :** DevOps (Ing. Info 3A, 2026-2027)

## 1. Objectif et architecture
Task API est une petite API REST Flask (environ 140 lignes, stockage en mémoire) qui permet de créer, lister,
modifier et supprimer des tâches, avec en plus `/health` et `/metrics`. Elle est empaquetée dans une image Docker
multi-stage (gunicorn, utilisateur non-root), publiée sur Docker Hub et déployée sur Kubernetes
(Deployment à 2 replicas, sondes readiness et liveness, limites de ressources, Service NodePort).

```
push / PR ─▶ GitHub Actions : tests ─▶ SAST ─▶ build + DAST ─▶ push Docker Hub ─▶ déploiement (kind) + test de fumée
local :  API ─métriques─▶ Prometheus ─▶ Grafana     API ─traces (OTLP)─▶ Jaeger     logs : JSON sur stdout
```

## 2. Organisation du binôme
Le travail a été découpé en six issues GitHub suivies sur un board GitHub Projects. Chaque issue a été faite
sur sa propre branche et mergée par une Pull Request relue par l'autre membre du binôme.

| Tâche | PR | Réalisée par | Relue par |
|-------|----|--------------|-----------|
| API REST + tests unitaires | #2 | Eya | Ghada |
| Dockerfile | #9 | Ghada | Eya |
| Pipeline CI/CD + SAST/DAST | #11 | Ghada | Eya |
| Stack d'observabilité (Prometheus, Grafana, Jaeger) | #12 | Eya | Ghada |
| Manifestes Kubernetes | #13 | Eya | Ghada |
| README et rapport | #14 | Ghada | Eya |

Les reviews ont amené des corrections concrètes : le pipeline échoue désormais si `/health` ne répond pas, `/health`
n'est plus compté dans les métriques, `/metrics` n'est plus journalisé et des lignes en double ont été supprimées.

## 3. Outils
| Domaine | Outil |
|---------|-------|
| Gestion de version et planification | Git, GitHub Issues, GitHub Projects, Pull Requests et reviews |
| CI/CD | GitHub Actions (tests → SAST → build + DAST + push → déploiement sur kind) |
| Conteneurs | Docker (multi-stage), Docker Compose, Docker Hub |
| Orchestration | Kubernetes (minikube en local, kind en CI) |
| Observabilité | Prometheus, Grafana, OpenTelemetry + Jaeger, logs JSON |
| Sécurité | Bandit (SAST), OWASP ZAP baseline (DAST) |

## 4. Observabilité
- **Métriques :** `http_requests_total{method,endpoint,status}` et l'histogramme `http_request_duration_seconds`,
  affichés dans un dashboard Grafana (requêtes/s, latence p95, taux d'erreur, total des requêtes).
- **Logs :** une ligne JSON par requête avec `level`, `path`, `status`, `duration_ms`, `request_id` et `trace_id`.
- **Tracing :** instrumentation Flask OpenTelemetry + un span personnalisé `store_task`, exportés vers Jaeger en OTLP.
  Le `trace_id` commun relie une ligne de log à sa trace.

## 5. Sécurité
- **SAST (Bandit) :** aucune alerte détectée sur le dossier `app/`. Le pipeline échoue en cas d'alerte de sévérité moyenne ou haute.
- **DAST (OWASP ZAP baseline) :** lancé en CI contre le conteneur en marche. Résultat : aucune alerte haute, 1 moyenne
  (en-tête `Content-Security-Policy` absent), 2 faibles (en-têtes `Cross-Origin-Resource-Policy` et `Permissions-Policy`
  absents) et 1 informative (contenu pouvant être mis en cache). Ces alertes ne bloquent pas le pipeline
  (`fail_action: false`) ; l'ajout de ces en-têtes est une amélioration possible. L'en-tête
  `X-Content-Type-Options: nosniff` est ajouté à chaque réponse.
- **Durcissement :** le conteneur tourne avec l'UID 10001 ; Kubernetes impose `runAsNonRoot` et
  `allowPrivilegeEscalation: false`.

## 6. Kubernetes
`kubectl apply -f k8s/` crée le Deployment et le Service. Les sondes appellent `/health`.
En local, l'API est accessible avec `minikube service task-api --url`. En CI, un cluster kind est créé,
l'image qui vient d'être poussée y est déployée, et un test de fumée appelle `/health`, `POST /tasks` et `/metrics`.

## 7. Leçons apprises
- Des petites PR liées aux issues rendent les reviews plus rapides et l'historique plus lisible.
- Un pipeline vert ne suffit pas : une boucle d'attente pouvait réussir alors que l'API ne répondait pas.
- La documentation doit reprendre les résultats réellement obtenus par les scans.
- Relier logs et traces par le `trace_id` accélère beaucoup le débogage.
- Le stockage est en mémoire : avec 2 replicas, chaque pod garde ses propres données (sur minikube, une
  tâche créée n'apparaissait que dans 6 réponses sur 10). Une base de données
  (par exemple PostgreSQL) serait l'étape suivante.

---
