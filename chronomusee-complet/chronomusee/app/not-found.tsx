import Link from "next/link";
export default function NotFound(){return <main className="section"><h1 style={{fontSize:48}}>Fiche introuvable</h1><p>Cette œuvre n'existe pas dans les archives consultables.</p><Link href="/musee">Retourner au musée →</Link></main>}
