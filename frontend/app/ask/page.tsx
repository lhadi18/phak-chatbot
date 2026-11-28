"use client";
import { FormEvent, useEffect, useState } from "react";
import { BookOpen, Send, RotateCcw, Sparkles } from "lucide-react";
import Shell from "@/components/Shell";
import { api, Citation } from "@/lib/api";
type Message={role:"assistant"|"user";text:string;sources?:Citation[]};
export default function AskPage(){
 const [messages,setMessages]=useState<Message[]>([{role:"assistant",text:"Welcome to Ask PHAK. Ask me about an aeronautical concept, and I’ll ground the explanation in the indexed handbook passages."}]);
 const [conversation,setConversation]=useState<string>();const [input,setInput]=useState("");const [busy,setBusy]=useState(false);const [error,setError]=useState("");
 const [chapter,setChapter]=useState("");
 useEffect(()=>{const sync=()=>setChapter(localStorage.getItem("phak.selectedChapter")||"");sync();window.addEventListener("phak-chapter-change",sync);return()=>window.removeEventListener("phak-chapter-change",sync);},[]);
 async function send(e?:FormEvent){e?.preventDefault();const message=input.trim();if(!message||busy||!chapter)return;setInput("");setError("");setMessages(m=>[...m,{role:"user",text:message}]);setBusy(true);
  try{const r=await api<{answer:string;conversation_id:string;sources:Citation[]}>("/api/chat",{method:"POST",body:JSON.stringify({message,conversation_id:conversation,chapter})});setConversation(r.conversation_id);setMessages(m=>[...m,{role:"assistant",text:r.answer,sources:r.sources}]);}
  catch(err){setError(err instanceof Error?err.message:"Could not reach the study assistant.");}
  finally{setBusy(false);}
 }
 return <Shell><div className="content"><div className="eyebrow">SOURCE-GROUNDED STUDY</div><h1>Ask PHAK</h1><p className="sub">Explore handbook concepts from your selected chapter and inspect the passages behind each answer.</p>
 <section className="panel" style={{marginTop:22}}><div className="panel-head"><h3><BookOpen size={16} style={{verticalAlign:"middle",marginRight:8}}/>PHAK study assistant</h3><button className="btn btn-outline" onClick={()=>{setMessages([]);setConversation(undefined);setError("");}}><RotateCcw size={13}/>Clear</button></div>
 <div className="chat-layout"><div className="messages">{messages.map((m,i)=><div key={i} className={"bubble "+m.role}>{m.text}{m.sources?.map((s,j)=><details className="citation" key={j}><summary>{s.document} · {s.chapter||"PHAK"}{s.section?" · "+s.section:""}{s.printed_page?" · p. "+s.printed_page:""}</summary><div className="excerpt">{s.excerpt}</div></details>)}</div>)}{busy&&<div className="bubble assistant"><Sparkles size={14}/> Searching the handbook and preparing an answer…</div>}</div>
 {error&&<div style={{padding:"0 16px 12px",color:"#b34c46",fontSize:12}}>{error}</div>}
 {!chapter&&<div className="empty">Select a chapter in the header to start studying.</div>}
 <form className="chat-compose" onSubmit={send}><input value={input} onChange={e=>setInput(e.target.value)} placeholder={chapter?"Ask about this chapter…":"Select a chapter first"} maxLength={4000} disabled={!chapter}/><button disabled={busy||!chapter||!input.trim()} className="btn btn-primary"><Send size={15}/>Send</button></form></div></section>
 <p className="muted" style={{marginTop:12}}>For operational decisions, consult current FAA publications, regulations, aircraft manuals, and a qualified instructor.</p>
 </div></Shell>;
}
