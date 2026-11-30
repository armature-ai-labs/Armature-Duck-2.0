import { html, useEffect, useRef, useState } from './vendor/preact-htm.module.js';
import { ARK_URL, blankDraft, draftFrom, isDirty, missingFields, requestMessages } from './ai-ui-state.js';

const CSS = `.ai-settings{padding:18px 20px;min-width:0}.ai-settings h2{margin:0 0 8px;font-size:20px}.ai-settings p{font-size:13px;line-height:1.65;color:var(--text-2);margin:8px 0}.ai-settings .ai-fields{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:14px 0}.ai-settings label{display:flex;flex-direction:column;gap:5px;font-size:13px;min-width:0}.ai-settings input,.ai-settings select,.ai-settings textarea{width:100%;min-width:0;box-sizing:border-box;border:1px solid var(--line,#d2d2d7);border-radius:9px;background:var(--surface,#fff);color:inherit;padding:9px;font:inherit}.ai-settings .ai-wide{grid-column:1/-1}.ai-settings .ai-check{flex-direction:row;align-items:center}.ai-settings .ai-check input{width:auto}.ai-settings .btn{border:0;border-radius:999px;padding:9px 15px;min-height:38px;font:inherit;font-size:14px;background:#e9e9ee;color:#242428;cursor:pointer}.ai-settings .btn.primary{background:#007aff;color:white}.ai-settings .btn:disabled{opacity:.4;cursor:default}.ai-settings .btn:focus-visible{outline:2px solid #007aff;outline-offset:2px}.ai-actions{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0}.ai-settings .ai-result{white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px}.ai-settings .ai-chat{border-top:1px solid var(--line,#ddd);margin-top:18px;padding-top:12px}.ai-settings .ai-message{white-space:pre-wrap;overflow-wrap:anywhere;border-radius:9px;padding:9px 11px;margin:7px 0;background:var(--surface-2,#f1f2f5);font-size:14px}.ai-settings .ai-message strong{font-size:12px;display:block;margin-bottom:3px}.ai-settings [role=alert]{color:var(--red,#b42318)}@media(max-width:480px){.ai-settings{padding:16px 12px}.ai-settings .ai-fields{grid-template-columns:1fr}.ai-settings .btn{max-width:100%;white-space:normal}}`;
if (!document.getElementById('ai-settings-css')) {
  const style = document.createElement('style'); style.id = 'ai-settings-css'; style.textContent = CSS; document.head.appendChild(style);
}

export function AiSettings({ api }) {
  const [data,setData] = useState(null), [form,setForm] = useState(blankDraft);
  const [selected,setSelected] = useState(''), [busy,setBusy] = useState(false);
  const [error,setError] = useState(''), [notice,setNotice] = useState(''), [tested,setTested] = useState(false);
  const [history,setHistory] = useState([]), [input,setInput] = useState('');
  const alive = useRef(false), controller = useRef(null), pending = useRef(false);
  const clearConversation = () => {setHistory([]);setInput('');setTested(false);setNotice('');};
  const apply = (response, id) => {
    setData(response);setSelected(id || '');
    setForm(draftFrom(response.connections.find(item=>item.id === id)));
  };
  const run = async (body, done) => {
    if (pending.current) return;
    pending.current = true;setBusy(true);setError('');
    const ctl = new AbortController();controller.current = ctl;
    try {
      const response = await api('/api/ai',body,24000,ctl.signal);
      if (!alive.current) return;
      if (!response.ok) {
        if (response.code === 'stale') clearConversation();
        setError(response.error || 'AI Request not completed');return;
      }
      done(response);
    } catch (error) {
      if (alive.current) setError(error?.name === 'AbortError' ? 'AI The request timed out or was canceled, please try again' : 'Web page connection interrupted, please try again');
    } finally {
      pending.current = false;
      if (alive.current) setBusy(false);
    }
  };
  useEffect(()=>{
    alive.current = true;
    run(undefined,response=>apply(response,response.current_id));
    return ()=>{alive.current = false;controller.current?.abort();};
  },[]);
  const saved = data?.connections.find(item=>item.id === selected);
  const dirty = isDirty(form,saved), missing = missingFields(form,saved);
  const ready = !!saved?.ready && !dirty && !busy;
  const edit = (key,value) => {setForm({...form,[key]:value});setError('');clearConversation();};
  const choose = id => {setSelected(id);setForm(draftFrom(data.connections.find(item=>item.id === id)));setError('');clearConversation();};
  const save = () => run({op:'save',connection:form},response=>{apply(response,response.saved_id);clearConversation();setNotice('Connection saved; saving will not contact the provider');});
  const select = () => run({op:'select',id:selected},response=>{apply(response,selected);clearConversation();setNotice('Already set as current connection');});
  const remove = () => run({op:'delete',id:selected},response=>{apply(response,'');clearConversation();setNotice('Connection deleted');});
  const test = () => {setTested(false);setNotice('');run({op:'test',id:selected,revision:saved.revision},response=>{
    if (response.id === selected && response.revision === saved.revision) {setTested(true);setNotice(response.text);}
  });};
  const send = () => {
    const content = input.trim();if (!content || !ready) return;
    const messages = requestMessages(history,content);
    run({op:'chat',id:selected,revision:saved.revision,messages},response=>{
      if (response.id === selected && response.revision === saved.revision) {
        setHistory([...messages,{role:'assistant',content:response.text}].slice(-10));setInput('');
      }
    });
  };
  return html`<section id="ai-settings" class="board ai-settings" data-ai-settings aria-label="AI Dialogue">
    <h2>AI Dialogue</h2>
    <p>After saving the text model connection, you can test and try out the chat.</p>
    ${error ? html`<p role="alert">${error}</p>` : null}
    ${!data ? html`<p>${busy ? 'Read AI Setting up…' : 'AI The setting is temporarily unavailable. Please set the web page password first and then refresh the page..'}</p>` : html`
    <label>Connection saved<select aria-label="Connection saved" value=${selected} disabled=${busy} onChange=${e=>choose(e.target.value)}>
      <option value="">Create a new connection</option>${data.connections.map(item=>html`<option value=${item.id}>${item.name || 'Unnamed draft'}${item.id === data.current_id ? '(current)' : ''}</option>`)}
    </select></label>
    <p data-ai-current>current: ${data.connections.find(item=>item.id === data.current_id)?.name || 'Not selected'} · Saved ${data.connections.length}/10</p>
    <div class="ai-actions"><button type="button" class="btn" data-ai="new" disabled=${busy || data.connections.length >= 10} onClick=${()=>choose('')}>Create a new connection</button></div>
    <fieldset disabled=${busy} style="border:0;padding:0;margin:0;min-width:0" data-ai-connection=${selected || ''}>
      <div class="ai-fields">
        <label>Connection name<input aria-label="Connection name" maxlength="80" value=${form.name} onInput=${e=>edit('name',e.target.value)} placeholder="For example: bean bag text model" /></label>
        <label>Provider<select aria-label="Provider" value=${form.provider} onChange=${e=>{
          const provider=e.target.value;setForm({...form,provider,base_url:provider === 'doubao_ark' ? ARK_URL : '',api_key:'',clear_key:false});setError('');clearConversation();
        }}><option value="doubao_ark">Bean bag·Ark text model</option><option value="openai_compatible">Others OpenAI Compatible interface</option></select></label>
        <label class="ai-wide">Base URL<input aria-label="Base URL" maxlength="500" value=${form.base_url} onInput=${e=>edit('base_url',e.target.value)} placeholder="https://%E6%9C%8D%E5%8A%A1%E5%9C%B0%E5%9D%80/v1" spellcheck="false" /></label>
        <label class="ai-wide">Model ID<input aria-label="Model ID" maxlength="200" value=${form.model} onInput=${e=>edit('model',e.target.value)} placeholder="Fill in the model provided by the console ID or access point ID" spellcheck="false" /></label>
        <label class="ai-wide">API Key<input type="password" aria-label="API Key" value=${form.api_key} maxlength="4096" autocomplete="new-password" onInput=${e=>edit('api_key',e.target.value)} placeholder=${saved?.key_configured ? 'Saved; leave blank to retain the same provider and address Key' : 'Not configured yet, you can save the draft first'} /></label>
        <label class="ai-check ai-wide"><input type="checkbox" checked=${form.clear_key} onChange=${e=>edit('clear_key',e.target.checked)} />Clear saved API Key</label>
        <label class="ai-check ai-wide"><input aria-label="No need API Key(Local service only)" type="checkbox" checked=${form.auth_mode === 'none'} onChange=${e=>edit('auth_mode',e.target.checked ? 'none' : 'bearer')} />No need API Key(Local service only)</label>
      </div>
    </fieldset>
    <details class="console-help"><summary>Key with connection instructions</summary><p>Key Only saved in the duck machine, the web page will not be echoed, and it will not enter the browser storage, log or diagnostic package. You must fill it out again after changing providers or addresses. Key, Or explicitly select local None Key Service.</p><p>Currently only web text trial chat is supported; the microphone, speaker and real-time voice have not yet been connected, and the conversation will not drive the robot..</p></details>
    ${missing.length ? html`<p data-ai-missing>To be completed: ${missing.join(', ')}.The draft can be saved. Only after it is completed and saved can it be tested and tried out..</p>` : dirty ? html`<p>There are unsaved modifications, please save them first..</p>` : null}
    <div class="ai-actions">
      <button class="btn primary" type="button" data-ai="save" disabled=${busy || !dirty || (!saved && data.connections.length >= 10)} onClick=${save}>Save connection</button>
      <button class="btn" type="button" data-ai="select" disabled=${!ready || data.current_id === selected} onClick=${select}>Set as current</button>
      <button class="btn" type="button" data-ai="delete" disabled=${busy || !saved} onClick=${remove}>Delete connection</button>
      <button class="btn" type="button" data-ai="test" disabled=${!ready} onClick=${test}>Test connection</button>
    </div>
    <p>Saving and selecting do not request the cloud; test connection sends a brief text request and may incur provider fees.</p>
    ${busy ? html`<p role="status">Processing…</p>` : null}
    ${notice ? html`<p class="ai-result" role="status" data-ai-tested=${tested}>${tested ? 'Test successful: ' : ''}${notice}</p>` : null}
    <div class="ai-chat"><strong>Text chat</strong><p>Only keep recent conversation context in memory for this page (up to 5 wheel, 12000 words); maximum input per entry 2000 words. Switching, modifying connections or leaving the settings page will be cleared and the chat history will not be saved..</p>
      <div aria-live="polite" data-ai-history>${history.map(message=>html`<div class="ai-message"><strong>${message.role === 'user' ? 'you' : 'Model'}</strong>${message.content}</div>`)}</div>
      <label>Trial chat content<textarea aria-label="Trial chat content" rows="3" maxlength="2000" disabled=${busy} value=${input} onInput=${e=>setInput(e.target.value)} placeholder="After activating the service and testing it, you can try chatting here" /></label>
      <div class="ai-actions"><button class="btn primary" type="button" data-ai="send" disabled=${!ready || !input.trim()} onClick=${send}>Send</button><button class="btn" type="button" data-ai="clear" disabled=${busy || (!history.length && !input)} onClick=${()=>{setHistory([]);setInput('');}}>Clear conversation</button></div>
    </div>
    <details class="console-help"><summary>The difference between text and voice interfaces</summary><p>Doubao real-time voice uses independent WebSocket Address and protocol, the voice address cannot be filled in here as a text interface. Real-time voice access will be configured separately later.</p></details>`}
  </section>`;
}
