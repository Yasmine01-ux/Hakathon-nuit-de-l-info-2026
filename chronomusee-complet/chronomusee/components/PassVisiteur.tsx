 "use client";
import { useState } from "react";
export default function PassVisiteur() {
  const [name,setName]=useState("");
  const [issued,setIssued]=useState(false);
  return <section className="panel" aria-label="Pass visiteur">
    <div className="meta">Votre accès au musée</div><h3>Pass visiteur temporel</h3>
    {!issued ? <><p>Créez un pass de visite symbolique pour votre exploration.</p>
      <input value={name} onChange={e=>setName(e.target.value)} placeholder="Votre prénom ou pseudonyme" maxLength={30}/>
      <button className="button" onClick={()=>setIssued(true)} disabled={!name.trim()}>Créer mon pass</button></>
      : <><p>Bienvenue, <strong>{name}</strong>. Votre pass ChronoMusée 2046 est activé.</p><span className="badge">VISITEUR · 2046</span>
      <div className="actions"><button className="button secondary" onClick={()=>{setIssued(false);setName("");}}>Réinitialiser</button></div></>}
  </section>;
}
