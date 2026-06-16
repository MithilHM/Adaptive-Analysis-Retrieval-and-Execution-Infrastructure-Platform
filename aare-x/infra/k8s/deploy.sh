#!/bin/bash

# AARE-X v2 Kubernetes Deployment Orchestrator
set -e

echo "=== Starting AARE-X Production Kubernetes Rollout ==="

# 1. Apply Namespace
echo "Creating Namespace..."
kubectl apply -f namespace.yaml

# 2. Apply ConfigMaps & Secrets
echo "Provisioning configuration environment variables..."
kubectl apply -f configmaps/app-config.yaml
kubectl apply -f secrets/app-secrets.yaml

# 3. Apply Service Deployments
echo "Launching service deployment pods..."
kubectl apply -f deployments/app-deployments.yaml

# 4. Apply Networking Services
echo "Configuring cluster routing service endpoints..."
kubectl apply -f services/app-services.yaml

# 5. Apply Horizontal Autoscaling
echo "Configuring CPU limits horizontal autoscaling..."
kubectl apply -f hpa/hpa.yaml

# 6. Apply Ingress Routing rules
echo "Configuring Nginx ingress paths..."
kubectl apply -f ingress/ingress.yaml

echo "=== AARE-X Kubernetes Deployment successfully completed ==="
kubectl get all -n aarex-production
