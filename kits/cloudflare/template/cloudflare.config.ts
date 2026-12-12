import { readFileSync } from "node:fs";
import { bindings, defineConfig } from "cf/config";

const profile = JSON.parse(readFileSync(new URL("./kit-profile.json", import.meta.url), "utf8"));
export default defineConfig(({mode}) => {
  if (profile.remote_deploy !== false || profile.plan !== "free") throw new Error("Evaluation policy required");
  if (mode !== "staging" && mode !== "production") throw new Error("Explicit staging/production mode required");
  const e = profile.environments[mode];
  if (e.account_id !== null || e.worker !== profile.slug + "-" + mode) throw new Error("Live or mismatched target");
  if (profile.environments.staging.d1_id !== null && profile.environments.staging.d1_id === profile.environments.production.d1_id) throw new Error("D1 collision");
  const env = {APP_ID:bindings.text(profile.app_id), ENVIRONMENT:bindings.text(mode)};
  if (profile.modules.includes("Database")) {
    if (!/^00000000-0000-4000-8000-00000000000[12]$/.test(e.d1_id)) throw new Error("Only synthetic database ID");
    env.DB = bindings.d1({id:e.d1_id,name:e.worker+"-db"});
  }
  return {worker:{
    name:e.worker,
    entrypoint:"src/index.mjs",
    compatibilityDate:"2026-11-23",
    workersDev:false,
    previewUrls:false,
    observability:{enabled:false},
    env
  }};
});
