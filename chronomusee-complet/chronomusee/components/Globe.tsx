 "use client";
import { useEffect, useRef } from "react";
export default function Globe() {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current; if (!canvas) return;
    const ctx = canvas.getContext("2d"); if (!ctx) return;
    let frame = 0, raf = 0;
    const draw = () => {
      const w = canvas.width, h = canvas.height, cx = w/2, cy = h/2, r = 135;
      ctx.clearRect(0,0,w,h);
      const grad = ctx.createRadialGradient(cx-45,cy-55,10,cx,cy,r);
      grad.addColorStop(0,"#38BDF8"); grad.addColorStop(1,"#0c3b65");
      ctx.beginPath(); ctx.arc(cx,cy,r,0,Math.PI*2); ctx.fillStyle=grad; ctx.fill();
      ctx.save(); ctx.beginPath(); ctx.arc(cx,cy,r,0,Math.PI*2); ctx.clip();
      ctx.strokeStyle="rgba(186,230,253,.28)"; ctx.lineWidth=1;
      for(let i=-2;i<=2;i++){ctx.beginPath();ctx.ellipse(cx,cy,r,Math.max(8,Math.abs(i)*25+8),0,0,Math.PI*2);ctx.stroke();}
      for(let i=0;i<6;i++){ctx.beginPath();ctx.ellipse(cx,cy,r*Math.abs(Math.cos(frame/90+i*.4)),r,0,0,Math.PI*2);ctx.stroke();}
      ctx.fillStyle="#34d399";
      for(let i=0;i<9;i++){const x=cx+Math.sin(i*12+frame/110)*r*.68;const y=cy+Math.cos(i*7)*r*.58;ctx.beginPath();ctx.ellipse(x,y,17,9,i*.7,0,Math.PI*2);ctx.fill();}
      ctx.restore();
      ctx.beginPath();ctx.arc(cx,cy,r+7,0,Math.PI*2);ctx.strokeStyle="rgba(245,158,11,.75)";ctx.lineWidth=2;ctx.stroke();
      frame++; raf=requestAnimationFrame(draw);
    };
    draw(); return ()=>cancelAnimationFrame(raf);
  },[]);
  return <canvas ref={ref} className="globe" width="430" height="320" aria-label="Globe animé représentant la Terre" role="img"/>;
}
