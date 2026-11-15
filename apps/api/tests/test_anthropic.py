import json
import httpx
import pytest
from app.config import settings
from app.providers.anthropic import AnthropicAdapter
from app.providers.base import CompletionRequest, ProviderError

REQUEST=CompletionRequest(prompt='A test task',model_id='configured-test-model',capability_name='Test',max_output_tokens=32)


def setup(monkeypatch, handler):
    monkeypatch.setattr(settings,'anthropic_api_key','test-key')
    client=httpx.AsyncClient
    monkeypatch.setattr(httpx,'AsyncClient',lambda **kw:client(transport=httpx.MockTransport(handler),**kw))
    return AnthropicAdapter()


async def test_anthropic_contract(monkeypatch):
    def handler(request):
        assert request.url.path=='/v1/messages'
        assert request.headers['x-api-key']=='test-key'
        assert json.loads(request.content)['max_tokens']==32
        return httpx.Response(200,json={'content':[{'type':'text','text':'Answer'}], 'model':'reported-model',
            'usage':{'input_tokens':10,'output_tokens':3},'stop_reason':'end_turn'},headers={'request-id':'req-123'})
    result=await setup(monkeypatch,handler).complete(REQUEST)
    assert result.text=='Answer'
    assert result.usage.input_tokens==10
    assert result.reported_model_id=='reported-model'
    assert result.provider_request_id=='req-123'


@pytest.mark.parametrize('usage',[None,{}, 'malformed', {'input_tokens':True,'output_tokens':-1}])
async def test_anthropic_unknown_usage(monkeypatch,usage):
    result=await setup(monkeypatch,lambda req:httpx.Response(200,json={'content':[{'type':'text','text':'Answer'}],'usage':usage})).complete(REQUEST)
    assert result.usage.input_tokens is None and result.usage.output_tokens is None


@pytest.mark.parametrize('status,category',[(400,'invalid_request'),(401,'authentication'),(429,'rate_limit'),(503,'unavailable')])
async def test_anthropic_errors_are_safe_and_single_attempt(monkeypatch,status,category):
    calls=[]
    def handler(req):
        calls.append(req)
        return httpx.Response(status,text='private provider detail')
    with pytest.raises(ProviderError) as caught:
        await setup(monkeypatch,handler).complete(REQUEST)
    assert caught.value.code.value==category
    assert 'private' not in str(caught.value)
    assert len(calls)==1


@pytest.mark.parametrize('body',[{}, {'content':[]},{'content':[{'type':'text','text':42}]}])
async def test_anthropic_invalid_output(monkeypatch,body):
    with pytest.raises(ProviderError):
        await setup(monkeypatch,lambda req:httpx.Response(200,json=body)).complete(REQUEST)
