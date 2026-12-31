import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import httpx
import gateway37 as gateway
import meter30
import neon16


class OfflineTransport(unittest.TestCase):
    def test_ledger(self):
        receipts = []
        def respond(request):
            if request.url.path == '/api/status':
                return httpx.Response(200, json=dict(data=dict(quota_per_unit=500000,quota_display_type='USD')))
            if request.url.path == '/api/log/token':
                return httpx.Response(200, json=dict(success=True,data=receipts))
            self.assertEqual(request.url.path, '/v1/chat/completions')
            body=json.loads(request.read())
            self.assertEqual((body['model'],body['reasoning_effort'],body['max_tokens']),('gemini-4-neon','high',32768))
            receipts.append(dict(created_at=int(gateway.time.time()),type=2,model_name=body['model'],
                                 quota=5000,prompt_tokens=16,completion_tokens=5))
            return httpx.Response(200,json=dict(choices=[dict(finish_reason='stop',message=dict(content='{"ok":1}'))],
                         usage=dict(prompt_tokens=16,completion_tokens=5,total_tokens=21),model=body['model']))
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            client=httpx.Client(transport=httpx.MockTransport(respond),base_url='https://offline.invalid')
            with (patch.multiple(meter30,G=root,D=root,R=root,CAP=3.2,RUN='demo'),
                  patch.object(meter30.budget16,'D',root),
                  patch.multiple(neon16,G=root,D=root,CAP=3.2,BASE='https://offline.invalid/'),
                  patch.object(gateway,'G',root),
                  patch.object(meter30.getpass,'getpass',return_value='dummy'),
                  patch.object(httpx,'Client',return_value=client)):
                c=gateway.Gateway('demo')
                try:
                    self.assertEqual(c.call('demo','unit','check'), dict(ok=1))
                finally:
                    c.close()
                row=json.loads((root/'meter-demo/cost.jsonl').read_text().splitlines()[-1])
                self.assertEqual((row['usd'],row['held'],row['tokens']),(0.01,0,21))
