 "use client";
import React, { Component, ReactNode } from "react";
type Props={children:ReactNode}; type State={bad:boolean};
const send=(message:string)=>{ if(typeof window==="undefined") return; fetch("/api/logs/client",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({component:"frontend-ui",endpoint:window.location.pathname,message})}).catch(()=>{}); };
export default class ErrorBoundary extends Component<Props,State>{
  state={bad:false};
  static getDerivedStateFromError(){return {bad:true};}
  componentDidCatch(error:Error){send(error.message);}
  componentDidMount(){window.addEventListener("error",this.onError);}
  componentWillUnmount(){window.removeEventListener("error",this.onError);}
  onError=(event:ErrorEvent)=>send(event.message);
  render(){return this.state.bad?<main className="container section"><h2>Une erreur est survenue</h2><p role="alert">Le problème a été consigné. Rechargez la page ou revenez plus tard.</p></main>:this.props.children;}
}
