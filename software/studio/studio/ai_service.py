"""Async boundary: disk/network never block the web loop or touch robot ports."""
import asyncio

from .ai_client import CompatibleClient, RequestControl, validate_messages
from .ai_connections import Connections, AiError


class AiService:
    def __init__(self, state_dir):
        self.store = Connections(state_dir)
        self.client = CompatibleClient()
        self.vision_client = CompatibleClient(timeout=55)   # Photos take longer to upload and read

    async def view(self):
        return await asyncio.to_thread(self.store.view)

    async def handle(self, body):
        if not isinstance(body, dict):
            raise AiError('validation', 'Request must be a JSON object')
        op = body.get('op')
        fields = {'save':{'op','connection'}, 'select':{'op','id'}, 'delete':{'op','id'},
                  'test':{'op','id','revision'}, 'chat':{'op','id','revision','messages'}}
        if not isinstance(op, str) or op not in fields or set(body) != fields[op]:
            raise AiError('validation', 'Unsupported AI operation or invalid fields')
        if op == 'save':
            item = await asyncio.to_thread(self.store.save,body['connection'])
            return {**await self.view(), 'saved_id':item['id']}
        ident = body['id']
        if (ident is not None and (not isinstance(ident,str) or len(ident) != 24)
                or (ident is None and op != 'select')):
            raise AiError('validation', 'Invalid connection ID')
        if op in ('select','delete'):
            await asyncio.to_thread(getattr(self.store,op),ident)
            return await self.view()
        config, generation = await asyncio.to_thread(self.store.private,ident,body['revision'])
        if (not all(config[k] for k in ('name','base_url','model'))
                or config['auth_mode'] == 'bearer' and not config['api_key']):
            raise AiError('incomplete', 'Save complete name, Base URL, Model ID, and auth settings first')
        messages = ([{'role':'user','content':'Reply only with: Connection successful'}] if op == 'test'
                    else validate_messages(body['messages']))
        control = RequestControl()
        try:
            result = await asyncio.wait_for(asyncio.to_thread(self.client.complete,config,messages,
                max_tokens=64 if op == 'test' else 512,cancel=control),22)
        except asyncio.CancelledError:
            control.cancel()
            raise
        except asyncio.TimeoutError:
            control.cancel()
            raise AiError('timeout','AI request timed out; retry shortly',504) from None
        result = await asyncio.to_thread(self.store.finish,generation,result)
        return {'id':ident, 'revision':config['revision'], 'text':result}

    async def complete_agent(self, messages, *, tools=None, max_tokens=2048, timeout=35):
        """Run an agent completion using the active saved AI connection with secret redaction."""
        view = await self.view()
        ident = view.get('current_id')
        if not ident:
            raise AiError('incomplete', 'Select an active AI connection in Settings -> AI Chat first')
        current = next((c for c in view.get('connections', []) if c.get('id') == ident), None)
        if not current:
            raise AiError('incomplete', 'Active AI connection not found')
        config, generation = await asyncio.to_thread(self.store.private, ident, current['revision'])
        control = RequestControl()
        try:
            result = await asyncio.wait_for(
                asyncio.to_thread(self.client.complete_agent, config, messages, tools=tools, max_tokens=max_tokens, cancel=control),
                timeout,
            )
        except asyncio.CancelledError:
            control.cancel()
            raise
        except asyncio.TimeoutError:
            control.cancel()
            raise AiError('timeout', 'AI agent request timed out; retry shortly', 504) from None
        if isinstance(result.get('text'), str) and result['text']:
            result['text'] = await asyncio.to_thread(self.store.finish, generation, result['text'])
        return result

    async def complete_vision(self, messages, *, max_tokens=700, timeout=60):
        """One-shot completion whose user message carries images (OpenAI image_url parts). Active connection only."""
        view = await self.view()
        ident = view.get('current_id')
        if not ident:
            raise AiError('incomplete', 'Add and activate an AI connection in Settings -> AI first (Claude can read photos)')
        current = next((c for c in view.get('connections', []) if c.get('id') == ident), None)
        if not current:
            raise AiError('incomplete', 'Active AI connection not found')
        config, generation = await asyncio.to_thread(self.store.private, ident, current['revision'])
        control = RequestControl()
        try:
            result = await asyncio.wait_for(asyncio.to_thread(
                self.vision_client.complete_agent, config, messages, tools=None, max_tokens=max_tokens, cancel=control), timeout)
        except asyncio.CancelledError:
            control.cancel()
            raise
        except asyncio.TimeoutError:
            control.cancel()
            raise AiError('timeout', 'Photo check timed out; retry shortly', 504) from None
        text = result.get('text') or ''
        if text:
            text = await asyncio.to_thread(self.store.finish, generation, text)
        return {'text': text, 'model': current.get('model'), 'provider': current.get('provider')}
