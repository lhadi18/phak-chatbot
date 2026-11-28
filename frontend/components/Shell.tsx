"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { ChartNoAxesCombined, ClipboardCheck, FileText, LayoutDashboard, MessageCircle, Plane, BookOpen } from "lucide-react";
import { api } from "@/lib/api";
const links = [
  ["/", "Dashboard", LayoutDashboard], ["/ask", "Ask PHAK", MessageCircle],
  ["/quiz", "Quiz / Test", ClipboardCheck], ["/progress", "My Progress", ChartNoAxesCombined],
  ["/handbook", "Sources", FileText],
] as const;
export default function Shell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const [chapters,setChapters]=useState<{chapter_number:string;title:string}[]>([]);
  const [selected,setSelected]=useState("");
  useEffect(()=>{
    api<{chapter_options:{chapter_number:string;title:string}[]}>("/api/documents").then(d=>setChapters(d.chapter_options)).catch(()=>{});
    setSelected(localStorage.getItem("phak.selectedChapter")||"");
  },[]);
  function selectChapter(value:string){
    setSelected(value);
    if(value) localStorage.setItem("phak.selectedChapter",value); else localStorage.removeItem("phak.selectedChapter");
    window.dispatchEvent(new Event("phak-chapter-change"));
  }
  return <div className="shell"><aside className="sidebar">
    <Link href="/" className="brand"><span className="brand-mark"><Plane size={18}/></span><span>PHAK Study Desk</span></Link>
    <div className="nav-label">Study workspace</div>
    {links.map(([href,label,Icon])=><Link key={href} href={href} className={"nav-link " + (path===href?"active":"")}><Icon size={17}/>{label}</Link>)}
    <div className="sidebar-foot">FAA handbook study companion<br/>Built for deliberate practice</div>
  </aside><main className="main"><header className="topbar"><div className="top-title">Pilot knowledge, grounded in the handbook</div><label style={{display:"flex",alignItems:"center",gap:8,fontSize:11,color:"#667586"}}>STUDY CHAPTER<select aria-label="Study chapter" value={selected} onChange={e=>selectChapter(e.target.value)} style={{maxWidth:250,padding:"8px 10px",border:"1px solid #dce3e8",borderRadius:7,background:"white",color:"#24384a"}}><option value="">Select a chapter</option>{chapters.map(c=><option key={c.chapter_number} value={c.chapter_number}>Chapter {c.chapter_number} · {c.title}</option>)}</select></label><div className="avatar">PS</div></header>{children}</main></div>;
}
