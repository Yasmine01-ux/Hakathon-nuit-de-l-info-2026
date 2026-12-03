import "./globals.css";
import ErrorBoundary from "@/components/ErrorBoundary";
import CopilotWidget from "@/components/CopilotWidget";
import Link from "next/link";
export const metadata={title:"ChronoMusée 2046",description:"Explorez les inventions et réussites de 2006 à 2046.",openGraph:{images:["/og-image.svg"]}};
export default function RootLayout({children}:{children:React.ReactNode}){
 return <html lang="fr"><body><div className="container">
  <nav className="nav" aria-label="Navigation principale"><Link className="brand" href="/">CHRONOMUSÉE 2046</Link>
   <div className="navlinks"><Link href="/">Accueil</Link><Link href="/musee">Les salles</Link><Link href="/visite">Visite</Link><Link href="/comment-ca-marche">Transparence IA</Link><Link href="/admin/logs">Salle des Machines</Link><Link href="/a-propos">À propos</Link></div>
  </nav><ErrorBoundary>{children}</ErrorBoundary><footer className="footer">ChronoMusée 2046 · Un musée fictif pour imaginer les futurs possibles.</footer></div><CopilotWidget/></body></html>;
}
