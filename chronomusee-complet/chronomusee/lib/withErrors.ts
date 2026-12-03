import { NextRequest, NextResponse } from "next/server";
import { logError } from "./logger";
export const withErrors = (handler: (req: NextRequest, ctx: any) => Promise<Response>) =>
  async (req: NextRequest, ctx: any) => {
    try { return await handler(req, ctx); }
    catch (e) {
      const message = e instanceof Error ? e.message : "Erreur inconnue";
      logError("backend-api", `${req.method} ${new URL(req.url).pathname}`, message);
      return NextResponse.json({ error: "Erreur serveur" }, { status: 500 });
    }
  };
