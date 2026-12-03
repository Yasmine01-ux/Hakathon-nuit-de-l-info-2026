import Link from "next/link";
import { notFound } from "next/navigation";
import { getExhibit } from "@/lib/exhibits";
export const dynamic="force-dynamic";
export default function ExhibitPage({params}:{params:{id:string}}){const item=getExhibit(params.id);if(!item)notFound();const uncertain=item.memory_status==="efface";
 return <main className="section"><Link href="/musee">← Retour aux salles</Link><div style={{marginTop:30}} className="eyebrow">{item.room} · {item.year}</div><h1 style={{fontSize:48}}>{item.title}</h1><p className="muted">Créateur : {item.creator}</p><div className="panel"><h3>Résumé</h3><p>{item.summary}</p><h3>Impact</h3><p>{item.impact}</p><h3>État des archives</h3><p>{uncertain?"Cette fiche est marquée comme effacée. Les informations disponibles ne permettent pas de confirmer les détails.":"Fiche conservée dans les archives du musée."}</p><div>{item.tags.map(t=><span className="badge" key={t} style={{marginRight:6}}>{t}</span>)}</div></div></main>}
