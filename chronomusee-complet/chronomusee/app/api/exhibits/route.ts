import { NextResponse } from "next/server";
import { loadExhibits } from "@/lib/exhibits";
export const GET=()=>NextResponse.json(loadExhibits());
