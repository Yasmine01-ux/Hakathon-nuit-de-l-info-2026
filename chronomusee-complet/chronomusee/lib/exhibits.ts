import fs from "fs";
import path from "path";
import { logError } from "./logger";
export type Exhibit = {
  id: string; title: string; year: number; room: string; expo_type: string;
  creator: string; summary: string; impact: string; memory_status: "net" | "efface"; tags: string[];
};
export function loadExhibits(): Exhibit[] {
  try { return JSON.parse(fs.readFileSync(path.join(process.cwd(), "data/exhibits.json"), "utf8")) as Exhibit[]; }
  catch (e) { logError("database-sqlite", "data/exhibits.json", e instanceof Error ? e.message : "Lecture impossible"); return []; }
}
export function getExhibit(id: string) { return loadExhibits().find(x => x.id === id); }
const norm = (s: string) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
export function searchExhibits(q: string, limit = 4): Exhibit[] {
  const words = norm(q).split(/[^a-z0-9]+/).filter(w => w.length > 2);
  if (!words.length) return [];
  return loadExhibits().map(x => {
    const hay = norm([x.title, x.summary, x.room, x.creator, ...x.tags].join(" "));
    return { x, score: words.filter(w => hay.includes(w)).length };
  }).filter(r => r.score > 0).sort((a,b) => b.score-a.score).slice(0, limit).map(r => r.x);
}
