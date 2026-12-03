import { db } from "./db";
export type Component = "frontend-ui" | "backend-api" | "database-sqlite" | "ai-copilote";
const DIAG: Record<Component, string> = {
  "frontend-ui": "Erreur d'affichage — vérifier le composant React cité.",
  "backend-api": "Exception serveur — vérifier les paramètres reçus.",
  "database-sqlite": "Échec SQLite ou JSON — vérifier permissions/schéma.",
  "ai-copilote": "Provider IA indisponible — bascule vers le mode sans IA."
};
export function logError(component: Component, endpoint: string, message: string, level: "ERROR" | "WARN" = "ERROR", diagnostic?: string) {
  try {
    db.prepare("INSERT INTO error_logs (created_at, level, component, endpoint, message, diagnostic) VALUES (?,?,?,?,?,?)")
      .run(new Date().toISOString(), level, component, endpoint, String(message).slice(0, 500), diagnostic ?? DIAG[component]);
  } catch (e) { console.error("logger failed", e); }
}
