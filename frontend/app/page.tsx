"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { BookOpen, ArrowUpRight, MessageCircle, ClipboardCheck, ChartNoAxesCombined, Plane, FileText } from "lucide-react";
import Shell from "@/components/Shell";
import { api } from "@/lib/api";
type Docs={chapter_count:number;indexed_chunks:number;documents:{document_id:string;edition:string;chapters:string[]}[]};
type Progress={overall_accuracy:number;questions_attempted:number;history:{score_percentage:number;created_at:string}[]};
export default function Dashboard(){
 const [docs,setDocs]=useState<Docs>();const [progress,setProgress]=useState<Progress>();
 useEffect(()=>{api<Docs>("/api/documents").then(setDocs).catch(()=>{});api<Progress>("/api/progress").then(setProgress).catch(()=>{});},[]);
 return <Shell><div className="content">
  <div className="eyebrow">Your flight training workspace</div><h1>Good to see you, Pilot.</h1><p className="sub">Build confident aeronautical knowledge, one clear answer at a time.</p>
  <section className="welcome"><div className="welcome-art"><Plane size={180} strokeWidth={1}/></div><div className="eyebrow">PHAK STUDY ASSISTANT</div><h2>Study with the source in view.</h2><p>Ask aviation questions, practice with handbook-based quizzes, and trace each explanation back to its source.</p><div className="welcome-actions"><Link href="/ask" className="btn btn-gold"><MessageCircle size={15}/>Ask a question</Link><Link href="/quiz" className="btn btn-white"><ClipboardCheck size={15}/>Start a quiz</Link></div></section>
  <div className="grid stats">
   <div className="card"><div className="stat-top"><span>HANDBOOK CHAPTERS</span><BookOpen size={16}/></div><div className="stat-value">{docs?.chapter_count ?? "—"}</div><div className="stat-note">Indexed and ready to explore</div></div>
   <div className="card"><div className="stat-top"><span>SOURCE DOCUMENTS</span><FileText size={16}/></div><div className="stat-value">{docs?.documents.length ?? "—"}</div><div className="stat-note">{docs?.indexed_chunks ?? 0} passages indexed</div></div>
   <div className="card"><div className="stat-top"><span>QUIZ ACCURACY</span><ChartNoAxesCombined size={16}/></div><div className="stat-value">{progress ? progress.overall_accuracy + "%" : "—"}</div><div className="stat-note">Across completed questions</div></div>
   <div className="card"><div className="stat-top"><span>QUESTIONS ANSWERED</span><ClipboardCheck size={16}/></div><div className="stat-value">{progress?.questions_attempted ?? 0}</div><div className="stat-note">Keep your knowledge current</div></div>
  </div>
  <div className="grid home-columns">
   <div><div className="section-head"><h3>Pick up where you left off</h3><span>Study tools</span></div><div className="card">
    <div className="feature"><div className="feature-icon"><MessageCircle size={18}/></div><div><h4>Ask PHAK</h4><p>Get a conversational explanation with chapter, section, and page references.</p><Link href="/ask" className="btn btn-outline">Open assistant <ArrowUpRight size={14}/></Link></div></div>
    <hr style={{border:0,borderTop:"1px solid #edf0f2",margin:"20px 0"}}/>
    <div className="feature"><div className="feature-icon"><ClipboardCheck size={18}/></div><div><h4>Practice quiz</h4><p>Choose a topic and difficulty. Review explanations and supporting passages after submitting.</p><Link href="/quiz" className="btn btn-outline">Build a quiz <ArrowUpRight size={14}/></Link></div></div>
   </div></div>
   <div><div className="section-head"><h3>Recent performance</h3><Link href="/progress" className="muted">See all</Link></div><div className="card">{progress?.history.length ? progress.history.slice(0,4).map((h,i)=><div className="activity-row" key={i}><span>{new Date(h.created_at).toLocaleDateString()}</span><strong>{h.score_percentage}%</strong></div>) : <div className="empty">Completed quiz results will show here.</div>}</div></div>
  </div>
 </div></Shell>;
}
