 "use client";
import { FormEvent, useState } from "react";
type Message={role:"user"|"assistant";text:string};
export default function CopilotWidget(){
  const [open,setOpen]=useState(false),[question,setQuestion]=useState(""),[busy,setBusy]=useState(false);
  const [messages,setMessages]=useState<Message[]>([{role:"assistant",text:"Bonjour, je suis l'Archiviste du ChronoMusée. Que souhaitez-vous explorer ?"}]);
  async function submit(e:FormEvent){e.preventDefault();if(!question.trim()||busy)return;
    const q=question.trim();setMessages(m=>[...m,{role:"user",text:q}]);setQuestion("");setBusy(true);
    try{const r=await fetch("/api/copilot",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({question:q})});
      const data=await r.json();setMessages(m=>[...m,{role:"assistant",text:data.answer??"Je ne peux pas répondre pour le moment."}]);
    }catch{setMessages(m=>[...m,{role:"assistant",text:"Le service est momentanément indisponible."}]);}
    finally{setBusy(false);}
  }
  return <><button className="button" style={{position:"fixed",right:20,bottom:20,zIndex:21}} onClick={()=>setOpen(v=>!v)} aria-expanded={open}> {open?"Fermer":"Parler à l'Archiviste"} </button>
  {open&&<aside className="chat" aria-label="Assistant du musée"><div style={{display:"flex",justifyContent:"space-between",alignItems:"center"}}><strong>Archiviste IA</strong><button className="badge" onClick={()=>setOpen(false)} aria-label="Fermer le copilote">Échap · Fermer</button></div>
    <div className="chatlog" aria-live="polite">{messages.map((m,i)=><p key={i}><strong>{m.role==="user"?"Vous":"Archiviste"} :</strong> {m.text}</p>)}</div>
    <form onSubmit={submit}><input value={question} onChange={e=>setQuestion(e.target.value)} placeholder="Posez une question…" aria-label="Votre question" disabled={busy}/><button className="button" disabled={busy||!question.trim()}>{busy?"Réponse…":"Envoyer"}</button></form>
  </aside>}</>;
}
