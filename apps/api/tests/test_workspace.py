from datetime import timedelta
import json
import pytest
from sqlalchemy import select, update
from app.persistence import database as persistence
from app.persistence.models import ExecutionRow, ExperimentRow, RunRow
from app.orchestration.execution import now
from app.worker import claim, process, recover
from app.providers.base import CompletionResult, ProviderError, DeliveryState


def comparison(client, **overrides):
    return client.post('/v1/labs', json={"goal":"Explain a tree", "candidates":[
        {"capability_id":"general-fast"}, {"capability_id":"general-strong"}], **overrides})


def test_history_idempotency_and_ownership(client):
    first = client.post('/v1/runs', json={"goal":"Explain a tree"}, headers={"Idempotency-Key":"same"})
    assert first.status_code == 200
    data = first.json()
    second = client.post('/v1/runs', json={"goal":"Explain a tree"}, headers={"Idempotency-Key":"same"})
    assert second.json()['run_id'] == data['run_id']
    assert data['execution']['metadata']['usage']['input_tokens'] == 0
    assert data['execution']['configuration']['mode'] == 'mock'
    assert client.get('/v1/runs').json()['items'][0]['run_id'] == data['run_id']
    assert client.get('/v1/runs/'+data['run_id']).headers['cache-control'] == 'no-store'
    assert client.post('/v1/runs', json={"goal":"different"}, headers={"Idempotency-Key":"same"}).status_code == 409
    client.post('/v1/auth/signup',json={"email":"other@example.com","password":"long-test-password"})
    assert client.get('/v1/runs/'+data['run_id']).status_code == 404
    assert client.get('/v1/runs').json()['items'] == []


def test_pagination(client):
    for i in range(3):
        client.post('/v1/runs',json={"goal":f"Explain {i}"})
    first=client.get('/v1/runs?limit=2').json()
    second=client.get('/v1/runs?limit=2&cursor='+first['next_cursor']).json()
    assert len(first['items']) == 2 and len(second['items']) == 1
    assert not set(x['run_id'] for x in first['items']) & set(x['run_id'] for x in second['items'])
    assert client.get('/v1/runs?limit=101').status_code == 422


@pytest.mark.asyncio
async def test_comparison_worker_export_assessments(client):
    response=comparison(client,repetitions=2)
    assert response.status_code == 202
    identifier=response.json()['id']
    assert len(response.json()['executions']) == 4
    assert comparison(client).status_code == 409
    work=claim()
    assert work[0] == identifier
    assert claim() is None
    await process(*work)
    data=client.get('/v1/labs/'+identifier).json()
    assert data['status']=='succeeded'
    assert all(e['status']=='succeeded' for e in data['executions'])
    target=data['executions'][0]['id']
    for body in [{"kind":"human","rating":"acceptable","notes":"Useful"},{"kind":"valid_json"},{"kind":"required_phrases","phrases":["mock"]}]:
        assert client.post(f'/v1/labs/{identifier}/executions/{target}/assessments',json=body).status_code==200
    exported=client.get('/v1/labs/'+identifier+'/export').json()
    assert exported['schema_version']=='mohalla-comparison-v1'
    assert len(exported['comparison']['executions'][0]['assessments'])==3
    assert 'api_key' not in json.dumps(exported)
    assert comparison(client).status_code==202


@pytest.mark.asyncio
async def test_partial_failure_and_unknown_usage(client,monkeypatch):
    class Adapter:
        key='script'
        async def complete(self, request):
            if request.capability_name=='Mohalla Strong':
                raise ProviderError('Unavailable',delivery_state=DeliveryState.RESPONSE_RECEIVED)
            return CompletionResult(text='answer')
    monkeypatch.setattr('app.orchestration.execution.get_adapter',lambda key:Adapter())
    identifier=comparison(client).json()['id']
    await process(*claim())
    data=client.get('/v1/labs/'+identifier).json()
    assert data['status']=='partial'
    assert data['executions'][0]['metadata']['usage']['input_tokens'] is None
    assert data['executions'][1]['status']=='failed'


def test_cancel_queued_without_worker(client):
    identifier=comparison(client).json()['id']
    data=client.post('/v1/labs/'+identifier+'/cancel',json={}).json()
    assert data['status']=='cancelled'
    assert all(e['status']=='cancelled' for e in data['executions'])
    assert claim() is None
    assert comparison(client).status_code==202


def test_expired_worker_does_not_replay(client):
    identifier=comparison(client).json()['id']
    work=claim()
    with persistence.SessionLocal() as db:
        db.execute(update(ExperimentRow).where(ExperimentRow.id==identifier).values(lease_until=now()-timedelta(seconds=1)))
        execution=db.scalar(select(ExecutionRow).where(ExecutionRow.experiment_id==identifier).order_by(ExecutionRow.ordinal))
        execution.status='dispatching'
        db.commit()
        recover(db)
    assert claim() is None
    data=client.get('/v1/labs/'+identifier).json()
    assert data['status']=='interrupted'
    assert data['executions'][0]['status']=='outcome_unknown'
    assert data['executions'][1]['status']=='cancelled'


def test_admission_failure_never_dispatches(client,monkeypatch):
    from sqlalchemy.exc import SQLAlchemyError
    from sqlalchemy.orm import Session
    def failure(self): raise SQLAlchemyError('private detail')
    called=[]
    monkeypatch.setattr(Session,'commit',failure)
    monkeypatch.setattr('app.orchestration.pipeline.get_adapter',lambda key:called.append(key))
    response=client.post('/v1/runs',json={"goal":"Explain a tree"})
    assert response.status_code==503 and not called


def test_labs_owner_isolation_and_limits(client):
    identifier=comparison(client).json()['id']
    assert comparison(client,repetitions=4).status_code==422
    client.post('/v1/auth/signup',json={"email":"labs-other@example.com","password":"long-test-password"})
    for suffix in ['', '/export']:
        assert client.get('/v1/labs/'+identifier+suffix).status_code==404
    assert client.post('/v1/labs/'+identifier+'/cancel',json={}).status_code==404
    assert client.get('/v1/labs').json()['items']==[]


def test_recover_completed_attempt_after_projection_failure(client):
    from app.orchestration.execution import recover_tasks
    data=client.post('/v1/runs',json={'goal':'Explain a tree'}).json()
    with persistence.SessionLocal() as db:
        row=db.get(RunRow,data['run_id'])
        row.status='running'
        row.output=''
        row.active_owner=row.user_id
        row.created_at=now()-timedelta(minutes=5)
        db.commit()
        recover_tasks(db)
        db.refresh(row)
        assert row.status=='succeeded' and row.output==data['output'] and row.active_owner is None


@pytest.mark.asyncio
async def test_cancel_during_call_prevents_remaining_dispatch(client,monkeypatch):
    identifier=comparison(client,repetitions=2).json()['id']
    calls=[]
    class Adapter:
        key='script'
        async def complete(self,request):
            calls.append(request)
            with persistence.SessionLocal() as db:
                db.execute(update(ExperimentRow).where(ExperimentRow.id==identifier).values(cancel_requested=True))
                db.commit()
            return CompletionResult(text='Completed active call')
    monkeypatch.setattr('app.orchestration.execution.get_adapter',lambda key:Adapter())
    await process(*claim())
    data=client.get('/v1/labs/'+identifier).json()
    assert len(calls)==1
    assert data['status']=='cancelled'
    assert data['executions'][0]['status']=='succeeded'
    assert all(e['status']=='cancelled' for e in data['executions'][1:])


@pytest.mark.asyncio
async def test_worker_cancellation_does_not_dispatch_next_call(client,monkeypatch):
    import asyncio
    identifier=comparison(client).json()['id']
    calls=[]
    class Adapter:
        key='script'
        async def complete(self,request):
            calls.append(request)
            raise asyncio.CancelledError
    monkeypatch.setattr('app.orchestration.execution.get_adapter',lambda key:Adapter())
    with pytest.raises(asyncio.CancelledError):
        await process(*claim())
    data=client.get('/v1/labs/'+identifier).json()
    assert len(calls)==1
    assert data['executions'][0]['status']=='outcome_unknown'
    assert data['executions'][1]['status']=='pending'


def test_stale_lease_token_cannot_execute(client):
    import asyncio
    identifier=comparison(client).json()['id']
    work=claim()
    asyncio.run(process(identifier,'wrong-token'))
    data=client.get('/v1/labs/'+identifier).json()
    assert all(e['status']=='pending' for e in data['executions'])


def test_legacy_owned_run_remains_readable(client):
    user=client.get('/v1/auth/me').json()['id']
    from uuid import uuid4
    identifier=str(uuid4())
    with persistence.SessionLocal() as db:
        db.add(RunRow(id=identifier,user_id=user,goal='Old task',preference='balanced',status='succeeded',output='Old answer'))
        db.commit()
    data=client.get('/v1/runs/'+identifier).json()
    assert data['output']=='Old answer' and data['execution'] is None
    assert data['created_at'].endswith('Z') or data['created_at'].endswith('+00:00')
