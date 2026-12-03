import Link from "next/link";
import { loadExhibits } from "@/lib/exhibits";
export const dynamic="force-dynamic";
export default function MuseumPage(){const items=loadExhibits();return <main className="section"><div className="eyebrow">Collections</div><h1 style={{fontSize:48}}>Les salles du musée</h1><p className="lead">Parcourez les fiches conservées dans nos archives.</p>
 <div className="grid">{items.map(x=><article className="exhibit-card" key={x.id}><div className="meta">{x.room} · {x.year}</div><h3>{x.title}</h3><p>{x.summary}</p><div className="muted">{x.creator}</div><div><span className="badge">{x.memory_status==="efface"?"Archive incomplète":"Archive vérifiée dans le musée"}</span></div><Link href={`/oeuvre/${x.id}`}>Consulter la fiche →</Link></article>)}</div></main>}
