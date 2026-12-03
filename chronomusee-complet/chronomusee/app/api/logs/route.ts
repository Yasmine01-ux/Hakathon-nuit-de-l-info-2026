import { NextRequest, NextResponse } from "next/server";
import { db } from "@/lib/db";
import { withErrors } from "@/lib/withErrors";
export const GET=withErrors(async(req:NextRequest)=>{
 const u=new URL(req.url),c=u.searchParams.get("component")??"",q=`%${(u.searchParams.get("q")??"").slice(0,100)}%`;
 const rows=db.prepare(`SELECT * FROM error_logs WHERE (?='' OR component=?) AND (message LIKE ? OR diagnostic LIKE ?) ORDER BY id DESC LIMIT 200`).all(c,c,q,q);
 return NextResponse.json(rows);
});
