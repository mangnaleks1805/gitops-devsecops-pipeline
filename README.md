# GitOps DevSecOps Pipeline (GitHub Actions + SonarQube + Trivy + Helm + ArgoCD)

End-to-end **CI/CD & GitOps** reference pipeline demonstrating automated testing, static code analysis (**SonarQube**), hardened multi-stage container builds (**Docker**), container vulnerability scanning (**Trivy**), **Helm** chart packaging, and declarative Kubernetes delivery (**ArgoCD**).

## Pipeline & GitOps Architecture

```mermaid
flowchart LR
    Dev["Developer Push / PR"] --> GHA["GitHub Actions CI"]
    GHA --> Test["Unit Tests"]
    Test --> Sonar["SonarQube Quality Gate"]
    Sonar --> Build["Multi-Stage Non-Root Docker Build"]
    Build --> Trivy["Trivy Image Vulnerability Scan"]
    Trivy --> ECR["Push Image to AWS ECR"]
    ECR --> Bump["Update Helm values.yaml Image Tag"]
    Bump --> Argo["ArgoCD Auto-Sync (Prune + Self-Heal)"]
    Argo --> EKS["Kubernetes (EKS / AKS) + HPA + PDB"]
```

## Repository Structure

```text
.
├── .github/workflows/
│   └── devsecops-ci.yml         # Test -> SonarQube -> Docker -> Trivy -> ECR -> Helm bump
├── app/
│   ├── app.py                   # Lightweight Python service (/healthz, /readyz, /metrics)
│   ├── test_app.py              # Unit tests
│   └── Dockerfile               # Multi-stage Alpine build running as non-root user
├── argocd/
│   ├── appproject.yaml          # ArgoCD AppProject RBAC boundary
│   └── application.yaml         # ArgoCD GitOps Application (auto-prune & self-heal)
├── helm/microservice/
│   ├── Chart.yaml
│   ├── values.yaml
│   └── templates/               # Deployment, Service, HPA, PDB, Ingress
└── sonar-project.properties     # SonarQube configuration
```

## Security & Reliability Highlights

* **Container Hardening**: Multi-stage `python:3.12-alpine` image running as non-root UID `10001` with `readOnlyRootFilesystem: true`, dropped Linux capabilities (`ALL`), and `allowPrivilegeEscalation: false`.
* **Shift-Left Security**: `SonarQube` code quality checks + `Trivy` CVE scanning (`HIGH,CRITICAL`) prior to registry push.
* **High Availability**: Kubernetes `HorizontalPodAutoscaler` (CPU/Memory), `PodDisruptionBudget` (`minAvailable: 1`), and separate `livenessProbe` / `readinessProbe` endpoints.
* **GitOps Drift Prevention**: `ArgoCD` configured with `selfHeal: true` and `prune: true` so cluster state stays strictly synced to Git.

## Local Verification

```bash
# Run unit tests
python -m unittest discover -s app -p "test_*.py" -v

# Build & run container locally
docker build -t devsecops-service:local -f app/Dockerfile app/
docker run --rm -p 8080:8080 devsecops-service:local

# Lint Helm chart (if helm is installed)
helm lint helm/microservice
```
