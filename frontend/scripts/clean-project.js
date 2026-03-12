#!/usr/bin/env node

const fs = require("fs");
const path = require("path");

const root = process.cwd();

const targets = [
  // Node and Expo caches
  "node_modules",
  ".expo",
  path.join("node_modules", ".cache"),
  // Lockfiles to force a clean reinstall
  "package-lock.json",
  // Android local Gradle and build outputs
  path.join("android", ".gradle"),
  path.join("android", "build"),
  path.join("android", "app", ".cxx"),
  path.join("android", "app", "build"),
  path.join("android", "app", "intermediates"),
  path.join("android", "app", "kotlin"),
  path.join("android", "app", "tmp"),
];

async function removeTarget(rel) {
  const targetPath = path.isAbsolute(rel) ? rel : path.join(root, rel);
  try {
    if (!fs.existsSync(targetPath)) {
      console.log(`➡️  skip: ${rel}`);
      return;
    }
    const stat = await fs.promises.lstat(targetPath);
    if (stat.isDirectory()) {
      await fs.promises.rm(targetPath, { recursive: true, force: true });
      console.log(`🧹 removed dir: ${rel}`);
    } else {
      await fs.promises.rm(targetPath, { force: true });
      console.log(`🧽 removed file: ${rel}`);
    }
  } catch (err) {
    console.warn(`⚠️  failed to remove ${rel}: ${err.message}`);
  }
}

async function main() {
  console.log("Starting clean...\n");
  for (const t of targets) {
    await removeTarget(t);
  }
  console.log("\n✅ Clean complete. Next: run 'npm install' then 'npx expo prebuild -p android'.");
}

main();
