# GitOps DevSecOps Pipeline

Minimal CI/CD and Kubernetes delivery project for a Python HTTP microservice (`orders-api`).

## Architecture

```text
Push / PR -> CI (.github/workflows/devsecops-ci.yml): unit+HTTP tests -> helm lint -> Docker build -> /healthz smoke test -> Trivy gate
Manual dispatch -> Publish (.github/workflows/publish-ghcr.yml): rebuilds from commit -> re-runs tests, /healthz smoke test & Trivy -> pushes ghcr.io/mangnaleks1805/orders-api:sha-<commit>
Phase A (Local now) -> kind load distinct tags (v1 -> v2) -> helm upgrade/rollback on kind-devops-test
Phase B (After push + publish) -> Argo CD syncs remote main -> Git revert + push for rollback
```

## Status (Tested vs. Untested)

* **Verified locally (22 Dec 2026):** 5 app tests, Helm lint/render, static checks, Docker builds, Trivy image scan (0 HIGH/CRITICAL), kind deployment, and Helm upgrade/rollback. The service returned healthy versions 1.0.0 -> 2.0.0 -> 1.0.0.
* **Untested:** Argo CD sync/rollback, revised GitHub Actions workflows, and GHCR publish/pull (remote main is unchanged until the local changes are published).
* **Important notes:**
  * `publish-ghcr.yml` is a manual (`workflow_dispatch`) rebuild from the checked-out commit—it does **not** promote CI's built artifact across workflows, though it tests, smoke-tests, and Trivy-scans the exact image before pushing.
  * No image has been published to `ghcr.io/mangnaleks1805/orders-api` yet.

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

## Phase B: Argo CD GitOps Sync & Rollback (After Push + Verified GHCR Image)

`argocd/application.yaml` tracks remote `main`. Only run this after these edits are pushed to `origin/main` and you have published a reachable immutable image tag (e.g., `sha-<7+>` via `publish-ghcr.yml`, with verified pull access from the cluster):

1. Install Argo CD in the disposable `kind-devops-test` context:
   ```bash
   kubectl --context kind-devops-test create namespace argocd
   kubectl --context kind-devops-test apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
   kubectl --context kind-devops-test wait --for=condition=available --timeout=180s deployment/argocd-server -n argocd
   ```
2. Set `image.tag` in `helm/microservice/values.yaml` to the verified published immutable tag (`sha-<commit>`), commit/push to `main`, and apply the Argo CD `Application`:
   ```bash
   kubectl --context kind-devops-test apply -f argocd/application.yaml
   kubectl --context kind-devops-test get application orders-api -n argocd
   kubectl --context kind-devops-test rollout status deployment/orders-api -n orders
   ```
3. **GitOps Rollback:** Update `image.tag` to a second published SHA tag and push to see Argo CD auto-sync; to roll back declaratively, revert the tag commit (`git revert <commit> && git push origin main`) and confirm Argo CD syncs `orders-api` back to the prior revision.

## Troubleshooting

* **`Set image.tag to an immutable SHA tag`:** Expected when rendering `values.yaml` alone (`image.tag` is empty until published). Pass `-f helm/microservice/values-local.yaml` for local `kind`.
* **`ImagePullBackOff` on `kind`:** Confirm `kind load docker-image orders-api:v1 --name devops-test` ran for local testing, or verify GHCR package pull access for remote tags.
* **Trivy exits `1`:** Rebuild without cache (`docker build --no-cache`) to pick up patched Alpine packages.
