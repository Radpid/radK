#!/bin/bash

echo "🚀 Migration de Next.js vers React + TypeScript + Redux + Vite"
echo "=============================================================="

# Sauvegarder l'ancien package.json
echo "📦 Sauvegarde de l'ancien package.json..."
cp package.json package-nextjs.json

# Remplacer package.json
echo "📦 Installation de la nouvelle configuration..."
cp package-react.json package.json

# Remplacer tsconfig.json
echo "⚙️ Configuration TypeScript..."
cp tsconfig-react.json tsconfig.json

# Installer les nouvelles dépendances
echo "📥 Installation des dépendances..."
npm install

# Supprimer les fichiers Next.js
echo "🗑️ Suppression des fichiers Next.js..."
rm -f next.config.ts
rm -f next-env.d.ts
rm -f eslint.config.mjs

# Créer le dossier pages s'il n'existe pas
mkdir -p src/pages

echo "✅ Migration terminée !"
echo ""
echo "Pour démarrer l'application :"
echo "  npm run dev"
echo ""
echo "Pour revenir à Next.js (si nécessaire) :"
echo "  cp package-nextjs.json package.json"
echo "  npm install"

