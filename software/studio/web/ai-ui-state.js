export const ARK_URL = 'https://ark.cn-beijing.volces.com/api/v3';
export const PRESET_URLS = {
  anthropic: 'https://api.anthropic.com/v1',
  openai: 'https://api.openai.com/v1',
  gemini: 'https://generativelanguage.googleapis.com/v1beta/openai',
  openrouter: 'https://openrouter.ai/api/v1',
  doubao_ark: ARK_URL,
  openai_compatible: '',
};
export const PROVIDER_LABELS = [
  ['anthropic', 'Anthropic (Claude)'],
  ['openai', 'OpenAI'],
  ['gemini', 'Google Gemini'],
  ['openrouter', 'OpenRouter'],
  ['openai_compatible', 'Custom OpenAI-Compatible API'],
  ['doubao_ark', 'Doubao Ark (Text)'],
];
export const blankDraft = () => ({name:'',provider:'anthropic',base_url:PRESET_URLS.anthropic,model:'',auth_mode:'bearer',api_key:'',clear_key:false});
export function draftFrom(item) {
  return item ? {...blankDraft(), ...Object.fromEntries(['id','name','provider','base_url','model','auth_mode'].map(k=>[k,item[k]]))} : blankDraft();
}
export function isDirty(form, saved) {
  const initial = draftFrom(saved);
  return Object.keys(initial).some(k=>form[k] !== initial[k]);
}
export function missingFields(form, saved) {
  const missing = [['name','Connection Name'],['base_url','Base URL'],['model','Model ID']].filter(([k])=>!form[k]?.trim()).map(([,label])=>label);
  const kept = saved?.key_configured && saved.provider === form.provider && saved.base_url === form.base_url && !form.clear_key;
  if (form.auth_mode === 'bearer' && !form.api_key.trim() && !kept) missing.push('API Key');
  return missing;
}
export function requestMessages(history, content) {
  const messages = [...history.slice(-8).map(m=>({...m})), {role:'user',content}];
  while (messages.length > 1 && messages.reduce((n,m)=>n+m.content.length,0) > 12000) messages.splice(0,2);
  return messages;
}
