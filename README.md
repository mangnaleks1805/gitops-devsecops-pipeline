# GitOps DevSecOps Pipeline

Minimal CI/CD and Kubernetes delivery project for a Python HTTP microservice (`orders-api`).

## Architecture

```text
Push / PR -> CI (.github/workflows/devsecops-ci.yml): unit+HTTP tests -> helm lint -> Docker build -> /healthz smoke test -> Trivy gate
Manual dispatch -> Publish (.github/workflows/publish-ghcr.yml): rebuilds from commit -> re-runs tests, /healthz smoke test & Trivy -> pushes ghcr.io/mangnaleks1805/orders-api:sha-<commit>
Phase A (Local now) -> kind load distinct tags (v1 -> v2) -> helm upgrade/rollback on kind-devops-test
Phase B (GitOps now verified) -> Argo CD syncs remote main -> Git revert + push for rollback
```

## Status (Tested vs. Untested)

* **Verified locally (22 Dec 2026):** 5 app tests, Helm lint/render, static checks, Docker builds, Trivy image scan (0 HIGH/CRITICAL), kind deployment, and Helm upgrade/rollback. The service returned healthy versions 1.0.0 -> 2.0.0 -> 1.0.0.
* **Verified GitOps (22 Dec 2026):** GitHub Actions CI and two [GHCR publish runs](https://github.com/mangnaleks1805/gitops-devsecops-pipeline/actions/workflows/publish-ghcr.yml) passed. Argo CD auto-synced the first public SHA-tagged image, upgraded to the second, then reverted to the first after a Git revert. Each deployment was Synced/Healthy and the HTTP version matched. [Upgrade commit](https://github.com/mangnaleks1805/gitops-devsecops-pipeline/commit/bb2b9619adfa968bffc6d8b1ab157680ea647fb7) | [Rollback commit](https://github.com/mangnaleks1805/gitops-devsecops-pipeline/commit/4fd4a7bf105435c28f79b6e07c05451c0ed15e4f).
* **Important notes:**
  * `publish-ghcr.yml` is a manual (`workflow_dispatch`) rebuild from the checked-out commit—it does **not** promote CI's built artifact across workflows, though it tests, smoke-tests, and Trivy-scans the exact image before pushing.
  * GHCR image publishing passed; the SHA-tagged image was pulled without credentials.

## Phase A: Local Helm Testing Now (No Push or GHCR Needed)

1. Run offline tests and lint:
   ```bash
   python -m unittest discover -s app -p "test_*.py" -v
   helm lint helm/microservice -f helm/microservice/values-local.yaml
   ```
2. Create a disposable local cluster and deploy **`v1`**, then upgrade to **`v2`** and roll back (distinct tags avoid overwriting a single tag):
   ```bash
   kind create cluster --name devops-test
   docker build -t orders-api:v1 -f app/Dockerfile app/
   kind load docker-image orders-api:v1 --name devops-test

   helm upgrade --install orders-api helm/microservice \
     --kube-context kind-devops-test -n orders --create-namespace \
     -f helm/microservice/values-local.yaml
   kubectl --context kind-devops-test rollout status deployment/orders-api -n orders

   # Build and roll out v2, then roll back to v1
   docker build --build-arg APP_VERSION=2.0.0 -t orders-api:v2 -f app/Dockerfile app/
   kind load docker-image orders-api:v2 --name devops-test
   helm upgrade orders-api helm/microservice \
     --kube-context kind-devops-test -n orders \
     -f helm/microservice/values-local.yaml --set image.tag=v2
   kubectl --context kind-devops-test rollout status deployment/orders-api -n orders

   # Verify HTTP /healthz (leave port-forward running in another terminal)
   kubectl --context kind-devops-test port-forward -n orders svc/orders-api 8080:80
   curl -fsS http://127.0.0.1:8080/healthz

   # Roll back Helm release to revision 1 (v1)
   helm rollback orders-api 1 --kube-context kind-devops-test -n orders
   ```
3. Clean up only the disposable cluster when finished:
   ```bash
   kind delete cluster --name devops-test
   ```

## Phase B: Argo CD GitOps Sync & Rollback

`argocd/application.yaml` tracks remote `main`. The default chart points to a verified public GHCR image. Create a fresh disposable cluster, or uninstall the Phase A Helm release before managing it with Argo CD.

1. Create a fresh disposable cluster and install Argo CD:
   ```bash
   kind create cluster --name devops-test
   kubectl --context kind-devops-test create namespace argocd
   kubectl --context kind-devops-test apply --server-side -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
   kubectl --context kind-devops-test wait --for=condition=available --timeout=180s deployment/argocd-server -n argocd
   ```
2. Apply the Argo CD Application using the already published image tag in values.yaml:
   ```bash
   kubectl --context kind-devops-test apply -f argocd/application.yaml
   kubectl --context kind-devops-test get application orders-api -n argocd
   kubectl --context kind-devops-test rollout status deployment/orders-api -n orders
   ```
3. **GitOps Rollback:** Update `image.tag` to a second published SHA tag and push to see Argo CD auto-sync; to roll back declaratively, revert the tag commit (`git revert <commit> && git push origin main`) and confirm Argo CD syncs `orders-api` back to the prior revision.

## Troubleshooting

* **`Set image.tag to an immutable SHA tag`:** Set a published tag in values.yaml, or pass local values. Pass `-f helm/microservice/values-local.yaml` for local `kind`.
* **`ImagePullBackOff` on `kind`:** Confirm `kind load docker-image orders-api:v1 --name devops-test` ran for local testing, or verify GHCR package pull access for remote tags.
* **Trivy exits `1`:** Rebuild without cache (`docker build --no-cache`) to pick up patched Alpine packages.
