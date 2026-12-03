import Link from "next/link";
import Globe from "@/components/Globe";
import PassVisiteur from "@/components/PassVisiteur";
export default function Home(){return <main>
 <section className="hero"><div className="eyebrow">Archives du futur · 2006—2046</div><h1>Le futur a<br/><span style={{color:"#F59E0B"}}>une mémoire.</span></h1>
 <p className="lead">Bienvenue au ChronoMusée 2046. Parcourez les inventions, les idées et les réussites qui ont transformé notre quotidien dans cet univers de prospective.</p>
 <div className="actions"><Link className="button" href="/musee">Entrer dans les salles</Link><Link className="button secondary" href="/visite">Préparer ma visite</Link></div><Globe/></section>
 <section className="section grid"><div><div className="meta">Explorer</div><h2>Des idées devenues possibles</h2><p>Découvrez les archives classées par salles, périodes et thèmes.</p><Link href="/musee">Explorer les œuvres →</Link></div><PassVisiteur/></section>
 </main>}
