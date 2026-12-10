import { html, useEffect, useRef, useState } from './vendor/preact-htm.module.js';
import { HoldToTalk, voiceConnection } from './voice-session.js';
import { LocalSpeechCapture } from './local-speech.js';

export function VoicePage({st, live, open, link}) {
  const [view,setView]=useState({state:'idle',message:'Press and hold to speak, release to let Brother Duck respond.',text:''});
  const latest=useRef(null), session=useRef(null), pointer=useRef(null), alive=useRef(false);
  const connection=voiceConnection(st,{live,open});
  const available=connection.connected && st?.mode==='motion';
  const supported=!!navigator.mediaDevices?.getUserMedia && !!(window.AudioContext || window.webkitAudioContext) && window.isSecureContext;
  latest.current={available,supported,link};
  useEffect(()=>{
    alive.current=true;
    const talk=new HoldToTalk({createRecognition:()=>new LocalSpeechCapture({
      recognize:pcm=>link.cmd('voice.recognize',{pcm},18000)}),
      ready:()=>latest.current.available && latest.current.supported && !document.hidden,
      send:text=>link.cmd('pad.op',{op:'voice',text,seq:++link.seq},4500),
      report:next=>{if(alive.current)setView(next);}});
    session.current=talk;
    const cancel=()=>{pointer.current=null; talk.cancel('This recording has been canceled');};
    const hidden=()=>{if(document.hidden)cancel();};
    window.addEventListener('blur',cancel); window.addEventListener('pagehide',cancel);
    document.addEventListener('visibilitychange',hidden);
    return ()=>{alive.current=false; talk.cancel(); window.removeEventListener('blur',cancel);
      window.removeEventListener('pagehide',cancel); document.removeEventListener('visibilitychange',hidden);};
  },[link]);
  useEffect(()=>{if(!available && session.current && ['listening','processing'].includes(session.current.state)) {
    pointer.current=null; session.current.cancel('The connection has been disconnected and the password has been canceled this time',true);
  }},[available]);
  const busy=view.state==='processing', listening=view.state==='listening';
  const begin=event=>{
    if(event.button!==0 || pointer.current!==null || busy || !available || !supported)return;
    event.preventDefault(); pointer.current=event.pointerId;
    event.currentTarget.setPointerCapture(event.pointerId); session.current.begin();
  };
  const release=event=>{
    if(pointer.current!==event.pointerId)return;
    pointer.current=null; session.current.release();
  };
  const cancel=()=>{if(pointer.current!==null){pointer.current=null;session.current.cancel();}};
  const stop=async()=>{
    pointer.current=null; session.current.cancel('Stopping walking…');
    const generation=session.current.generation;
    session.current.update('processing','Stopping walking…');
    const response=await link.cmd('pad.op',{op:'voice',text:'Stop',seq:++link.seq},4500);
    if(alive.current && generation===session.current.generation)session.current.update(response.ok?'done':'error',
      response.ok?'Requested to stop walking':response.reason || response.error);
  };
  const testSound=async()=>{
    pointer.current=null; session.current.cancel('Let Brother Duck scream…');
    const generation=session.current.generation;
    session.current.update('processing','Let Brother Duck scream…');
    const response=await link.cmd('pad.op',{op:'voice',text:'Brother Duck',seq:++link.seq},4500);
    if(alive.current && generation===session.current.generation)session.current.update(response.ok?'done':'error',
      response.ok?'Brother Duck has been asked to call':response.reason || response.error);
  };
  let notice=connection.notice || (st?.mode!=='motion'?'Please let Brother Duck get ready and try again.':null);
  if(!notice && !window.isSecureContext)notice='This page cannot use the microphone yet. Please open it on your computer or use a safe link.';
  else if(!notice && !navigator.mediaDevices?.getUserMedia)notice='This browser is temporarily unable to receive audio, please try another browser.';
  if(!notice && view.state==='idle')notice='First hold Brother Duck steady, then press and hold to say the action command, release to send';
  return html`<section class="vc-page" aria-labelledby="voice-title" data-state=${view.state}>
    <header class="vc-heading"><div><h1 id="voice-title">Brother Duck, listen to me</h1><p>Barking, sitting, standing, taking a small step, press and hold to control.</p></div>
      <span class="vc-connection" data-online=${connection.connected}><i></i>${connection.label}</span></header>
    <div class="vc-stage">
      <div class="vc-orbit" data-active=${available && supported}>
        <button type="button" class="vc-talk" aria-label="Press and hold to speak, release to send" aria-pressed=${listening}
          disabled=${!available || !supported || busy} onPointerDown=${begin} onPointerUp=${release}
          onPointerCancel=${cancel} onLostPointerCapture=${cancel} onContextMenu=${event=>event.preventDefault()}
          onKeyDown=${event=>{if(event.code==='Enter'&&!event.repeat){event.preventDefault();session.current.begin();}}}
          onKeyUp=${event=>{if(event.code==='Enter'){event.preventDefault();session.current.release();}}}>
          <svg width="48" height="58" viewBox="0 0 48 58" aria-hidden="true" fill="none"><rect x="15" y="3" width="18" height="32" rx="9" stroke="currentColor" stroke-width="3"/><path d="M7 25v3a17 17 0 0 0 34 0v-3M24 45v9M15 54h18" stroke="currentColor" stroke-width="3" stroke-linecap="round"/></svg>
          <strong>${!connection.connected?'Waiting for Brother Duck':listening?'Release to send':busy?'Processing':'Press and hold to speak'}</strong>
          <span>${!connection.connected?'Once connected, you can talk.':listening?'I’m listening':busy?'Wait a moment':'Press and hold · Talk · Release'}</span>
        </button>
      </div>
      <p class="vc-status" role="status" aria-live="polite">${notice || view.message}</p>
      <div class="vc-transcript" aria-label="If recognized">${view.text?html`<span>I heard you say</span><p>“${view.text}”</p>`:html`<p>Say one action at a time, release it and send it.</p>`}</div>
      <button type="button" class="vc-test" disabled=${!available || busy || listening} onClick=${testSound}>Give a try <span>Listen to the call and look at the duck’s beak</span></button>
      <button type="button" class="vc-stop" disabled=${!available} onClick=${stop}><span aria-hidden="true">■</span> Stop walking</button>
    </div>
    <footer class="vc-footer"><p class="vc-examples">Try saying <b>“Brother Duck”</b><b>“stand up”</b><b>“Start walking”</b><b>“Sit down”</b></p>
      <details><summary>More passwords and how to use them</summary><p class="vc-examples"><b>“Forward”</b><b>“Back”</b><b>“Turn left”</b><b>“Turn right”</b><b>“Stop”</b><b>“Somersault”</b></p><p>First hold Brother Duck steady and say ”stand up”. After standing firm, say ”start walking” once, and then give the command to move, sit down or do somersaults; you can also<a href="#/remote/control">Remote control page</a>On. It will automatically stop after moving a small step, and the single skill will end according to the original action..</p>
      <p class="vc-privacy">Only listens when pressed, and will be recognized by Brother Duck when released. The web page does not save the recording. Press and hold Enter Can also talk.</p></details></footer>
  </section>`;
}
