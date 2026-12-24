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

| Issue / PR | Réalisée par | Relue par |
|------------|--------------|-----------|
| 1. API REST + tests unitaires | Eya | Ghada |
| 2. Dockerfile | Ghada | Eya |
| 3. Pipeline CI/CD + SAST/DAST | Ghada | Eya |
| 4. Stack d'observabilité (Prometheus, Grafana, Jaeger) | Eya | Ghada |
| 5. Manifestes Kubernetes | Eya | Ghada |
| 6. README | Ghada | Eya |

*(Insérer une capture du board et d'une PR relue.)*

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

*(Insérer les captures : dashboard Grafana, trace Jaeger, exemple de logs.)*

## 5. Sécurité
- **SAST (Bandit) :** une alerte de niveau moyen, B104 « écoute sur toutes les interfaces » sur `app.run(host="0.0.0.0")`.
  Corrigée dans la PR #_ : l'hôte est lu dans la variable `HOST` (par défaut `127.0.0.1`). Le scan est maintenant propre.
- **DAST (OWASP ZAP baseline) :** lancé en CI contre le conteneur en marche. Résultat : _ alertes
  *(à compléter depuis l'artefact `zap-report`)*. L'en-tête `X-Content-Type-Options: nosniff` est ajouté à chaque réponse.
- **Durcissement :** le conteneur tourne avec l'UID 10001 ; Kubernetes impose `runAsNonRoot` et
  `allowPrivilegeEscalation: false`.

## 6. Kubernetes
`kubectl apply -f k8s/` crée le Deployment et le Service. Les sondes appellent `/health`.
En local, l'API est accessible avec `minikube service task-api --url`. En CI, un cluster kind est créé,
l'image qui vient d'être poussée y est déployée, et un test de fumée appelle `/health`, `POST /tasks` et `/metrics`.

*(Insérer une capture de `kubectl get pods,svc` et de l'API qui répond.)*

## 7. Leçons apprises
- Des petites PR liées aux issues rendent les reviews plus rapides et l'historique plus lisible.
- Lancer les scans de sécurité dans le pipeline détecte les problèmes avant qu'ils n'arrivent dans l'image.
- Relier logs et traces par le `trace_id` accélère beaucoup le débogage.
- Le stockage est en mémoire : avec 2 replicas, chaque pod garde ses propres données. Une base de données
  (par exemple PostgreSQL) serait l'étape suivante.
