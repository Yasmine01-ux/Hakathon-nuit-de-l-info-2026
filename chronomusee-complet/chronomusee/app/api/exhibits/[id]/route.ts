import { NextRequest, NextResponse } from "next/server";
import { getExhibit } from "@/lib/exhibits";
export async function GET(_req:NextRequest,{params}:{params:{id:string}}){const item=getExhibit(params.id);return item?NextResponse.json(item):NextResponse.json({error:"Fiche introuvable"},{status:404});}
