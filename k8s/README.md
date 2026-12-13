# Kubernetes lab (local only)

Production stays on **systemd + Cloudflare Tunnel** on lovebali. This directory is for learning and integration tests with **kind** or **k3d**.

## Prerequisites

- Docker
- [kind](https://kind.sigs.k8s.io/) or [k3d](https://k3d.io/)

## kind quick start

```bash
kind create cluster --name worker53-lab
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/configmap.yaml
kubectl create secret generic worker53-env --from-env-file=.env.example --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f k8s/deployment.yaml -f k8s/service.yaml -f k8s/ingress.yaml
kubectl -n worker53 wait --for=condition=available deployment/worker53 --timeout=120s
kubectl -n worker53 port-forward svc/worker53 8765:80
curl -sS http://127.0.0.1:8765/health
```

## Cleanup

```bash
kind delete cluster --name worker53-lab
```