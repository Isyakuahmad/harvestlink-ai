import { readFileSync } from "node:fs";
import { Script } from "node:vm";

const dashboardPath = new URL("../backend/app/static/dashboard.html", import.meta.url);
const html = readFileSync(dashboardPath, "utf8");
const match = html.match(/<script>([\\s\\S]*?)<\\/script>/);
if (!match) {
  throw new Error("Dashboard inline script was not found.");
}

new Script(match[1], { filename: "dashboard.js" });

const ids = new Set([...html.matchAll(/\\bid="([^"]+)"/g)].map((item) => item[1]));
const referencedIds = new Set([...match[1].matchAll(/\\$\\("([^"]+)"\\)/g)].map((item) => item[1]));
const missingIds = [...referencedIds].filter((id) => !ids.has(id));
if (missingIds.length) {
  throw new Error("Dashboard references missing elements: " + missingIds.join(", "));
}

console.log("Dashboard JavaScript syntax and DOM references are valid.");
