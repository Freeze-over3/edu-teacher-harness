import fs from "node:fs";
import path from "node:path";

const profileDir = process.argv[2];
if (!profileDir) throw new Error("usage: install-startup-plugin.mjs <profile-dir>");

const source = path.resolve("packages/composition/vendor/dsh-startup-screen");
const vendor = path.join(profileDir, "vendor", "dsh-startup-screen");
const installed = path.join(profileDir, "node_modules", "dsh-startup-screen");

fs.rmSync(vendor, { recursive: true, force: true });
fs.rmSync(installed, { recursive: true, force: true });
fs.mkdirSync(path.dirname(vendor), { recursive: true });
fs.cpSync(source, vendor, { recursive: true });
fs.mkdirSync(path.dirname(installed), { recursive: true });
fs.cpSync(source, installed, { recursive: true });

const packagePath = path.join(profileDir, "package.json");
const pkg = JSON.parse(fs.readFileSync(packagePath, "utf8"));
pkg.dependencies = pkg.dependencies || {};
pkg.dependencies["dsh-startup-screen"] = "file:vendor/dsh-startup-screen";
const bundles = pkg.dsh?.profile?.bundles;
if (Array.isArray(bundles) && !bundles.includes("dsh-startup-screen")) {
  bundles.push("dsh-startup-screen");
}
fs.writeFileSync(packagePath, JSON.stringify(pkg, null, 2) + "\n");
