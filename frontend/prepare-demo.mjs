// Copies the recorded responses into public/demo for the read-only demo build only, so normal builds never contain them.
import { cpSync, mkdirSync, rmSync } from "node:fs";
rmSync("public/demo", { recursive: true, force: true });
mkdirSync("public", { recursive: true });
cpSync("demo-data", "public/demo", { recursive: true });
