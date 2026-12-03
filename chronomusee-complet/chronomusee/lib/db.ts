import Database from "better-sqlite3";
import fs from "fs";
import path from "path";

const dataDir = path.join(process.cwd(), "data");
if (!fs.existsSync(dataDir)) fs.mkdirSync(dataDir, { recursive: true });

const globalForDb = globalThis as typeof globalThis & { museumDb?: Database.Database };
export const db = globalForDb.museumDb ?? new Database(path.join(dataDir, "logs.db"));
if (process.env.NODE_ENV !== "production") globalForDb.museumDb = db;

db.pragma("journal_mode = WAL");
db.exec(`CREATE TABLE IF NOT EXISTS error_logs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at TEXT NOT NULL,
  level TEXT NOT NULL,
  component TEXT NOT NULL,
  endpoint TEXT,
  message TEXT NOT NULL,
  diagnostic TEXT NOT NULL
)`);
