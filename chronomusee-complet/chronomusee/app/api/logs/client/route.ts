import { NextRequest, NextResponse } from "next/server";
import { logError, type Component } from "@/lib/logger";
import { withErrors } from "@/lib/withErrors";
const allowed:Component[]=["frontend-ui","backend-api","database-sqlite","ai-copilote"];
export const POST=withErrors(async(req:NextRequest)=>{
 const body=await req.json();const component=allowed.includes(body.component)?body.component:"frontend-ui";
 logError(component,String(body.endpoint??"").slice(0,200),String(body.message??"Erreur navigateur").slice(0,500));
 return NextResponse.json({ok:true});
});
