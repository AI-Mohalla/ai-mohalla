import asyncio
import csv
import json
import math
import random
import statistics
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Literal
from pydantic import Field, model_validator
from app.domain.catalog import Frozen, FactsCatalog, Measurement, digest
from app.domain.models import Preference
from app.domain.registry import RegistrySnapshot
from app.orchestration.policies import PolicyContext, RoutingOptions, WEIGHTS, make_context, route_policy
from app.providers.base import CompletionRequest, CompletionResult, ProviderError


class Task(Frozen):
    id: str
    group: str
    category: Literal['extraction_json', 'math', 'classification']
    split: Literal['dev', 'test']
    prompt: str = Field(min_length=1, max_length=20000)
    expected: dict | str | float
    grader: Literal['json_fields', 'numeric', 'exact_match']
    tolerance: float = Field(default=0, ge=0)
    source: str = 'authored-by-team'
    license_note: str = 'Project-authored synthetic tasks; no personal data.'


class Study(Frozen):
    version: Literal['study-v1'] = 'study-v1'
    registry: RegistrySnapshot
    facts: FactsCatalog = Field(default_factory=FactsCatalog)
    policies: tuple[str, ...] = ('legacy_rules', 'cheapest', 'catalog_aware', 'random:0', 'random:1', 'random:2')
    preference: Preference = Preference.BALANCED
    max_output_tokens: int = Field(default=256, ge=1, le=4096)
    max_calls: int = Field(default=500, gt=0)
    temperature: float = Field(default=0, ge=0, le=2)
    seed: int = 1729
    accuracy_margin: float = Field(default=0.05, ge=0, le=1)
    maximum_cost_ratio: float = Field(default=2, ge=1)


def load_tasks(path):
    tasks = [Task.model_validate_json(line) for line in Path(path).read_text().splitlines() if line.strip()]
    if len({t.id for t in tasks}) != len(tasks): raise ValueError('Duplicate task IDs')
    groups = {}
    for task in tasks:
        if task.group in groups and groups[task.group] != task.split: raise ValueError('Related task group leaks across splits')
        groups[task.group] = task.split
    if not tasks or {t.split for t in tasks} != {'dev', 'test'}: raise ValueError('Both dev and test tasks are required')
    return tasks


def grade(task, text):
    try:
        if task.grader == 'json_fields':
            actual = json.loads(text)
            return isinstance(actual, dict) and all(k in actual and actual[k] == v and type(actual[k]) is type(v) for k,v in task.expected.items())
        if task.grader == 'numeric':
            value = float(text.strip())
            return math.isfinite(value) and abs(value - float(task.expected)) <= task.tolerance
        return text.strip().casefold() == str(task.expected).strip().casefold()
    except (ValueError, TypeError, AttributeError):
        return False


def manifest(study, tasks):
    return {'study': study.model_dump(mode='json'), 'tasks': [t.model_dump(mode='json') for t in tasks],
        'weights': WEIGHTS, 'grader_version': 'deterministic-v1', 'policy_version': 'catalog-routing-v1',
        'classifier_version': 'keyword-categories-v1'}


def preregister(study, tasks, path):
    value = manifest(study, tasks)
    payload = {'manifest': value, 'sha256': digest(value), 'registered_at': datetime.now(timezone.utc).isoformat()}
    with Path(path).open('x') as file: json.dump(payload, file, indent=2)
    return payload


def verify_registration(study, tasks, path):
    registration = json.loads(Path(path).read_text())
    expected = digest(manifest(study, tasks))
    if registration['sha256'] != expected or digest(registration['manifest']) != expected:
        raise ValueError('Pre-registration mismatch: tasks, evidence or configuration changed')


def records(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()] if Path(path).exists() else []


def pair_key(study, task, capability, mode):
    # Calibration may change after dev recording. Bind the actual generation inputs, not learned evidence.
    return digest({'task': task.model_dump(mode='json'), 'capability': capability.model_dump(mode='json'),
        'temperature': study.temperature, 'max_output_tokens': study.max_output_tokens, 'mode': mode})


async def collect(study, tasks, output, split, adapter_for, *, mode='mock', registration=None, max_calls=None):
    if split == 'test':
        if not registration: raise ValueError('Test recording requires pre-registration')
        verify_registration(study, tasks, registration)
    existing = records(output)
    done = {r['key'] for r in existing}
    calls = 0
    cap = min(study.max_calls, max_calls or study.max_calls)
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    for task in tasks:
        if task.split != split: continue
        for capability in study.registry.capabilities:
            key = pair_key(study, task, capability, mode)
            if key in done: continue
            if calls >= cap: return calls
            started = perf_counter()
            result, error, delivery = None, None, None
            try:
                async with asyncio.timeout(60):
                    result = await adapter_for(capability.provider_key).complete(CompletionRequest(prompt=task.prompt,
                        model_id=capability.model_id, capability_name=capability.name,
                        temperature=study.temperature, max_output_tokens=study.max_output_tokens))
            except ProviderError as exc:
                error, delivery = exc.code.value, exc.delivery_state.value
            except (TimeoutError, asyncio.CancelledError):
                # Cancellation is recorded before propagation, so resume never silently repeats the pair.
                error, delivery = 'interrupted', 'unknown'
                if asyncio.current_task().cancelling():
                    with Path(output).open('a') as file:
                        file.write(json.dumps({'key':key, 'task_id':task.id, 'model_id':capability.id, 'split':split,
                            'mode':mode, 'error':'interrupted', 'delivery_state':'unknown', 'passed':False, 'result':None,
                            'latency_ms':int((perf_counter()-started)*1000)})+'\n')
                    raise
            row = {'key':key, 'task_id':task.id, 'model_id':capability.id, 'split':split, 'mode':mode,
                'predicted_category': make_context(task.prompt, study.preference, ()).category,
                'result': result.model_dump(mode='json') if result else None, 'error': error, 'delivery_state':delivery,
                'passed': grade(task, result.text) if result else False, 'latency_ms':int((perf_counter()-started)*1000),
                'timestamp':datetime.now(timezone.utc).isoformat(), 'configuration_hash':digest(manifest(study,tasks))}
            with Path(output).open('a') as file:
                file.write(json.dumps(row, allow_nan=False)+'\n')
                file.flush()
            done.add(key)
            calls += 1
    return calls


def select_records(study, tasks, raw, mode):
    index = {}
    by_task = {t.id:t for t in tasks}
    by_model = {m.id:m for m in study.registry.capabilities}
    for row in raw:
        if row.get('mode') != mode: continue
        task, model = by_task.get(row['task_id']), by_model.get(row['model_id'])
        if task is None or model is None or row['key'] != pair_key(study,task,model,mode): continue
        pair = (task.id,model.id)
        if pair in index: raise ValueError('Duplicate recorded task/model pair')
        index[pair] = row
    return index


def calibrate(study, tasks, raw, mode):
    from app.domain.catalog import facts_for
    index = select_records(study, tasks, raw, mode)
    dev = [t for t in tasks if t.split == 'dev']
    calibrated = []
    for model in study.registry.capabilities:
        measurements = {}
        for category in sorted({make_context(t.prompt,study.preference,()).category for t in dev}):
            subset = [t for t in dev if make_context(t.prompt,study.preference,()).category == category]
            if any((t.id,model.id) not in index for t in subset): raise ValueError('Complete dev records before calibration')
            rows = [index[t.id,model.id] for t in subset]
            measurements[category] = Measurement(mode=mode, accuracy=sum(grade(t, r['result']['text']) if r.get('result') else False for t,r in zip(subset,rows))/len(rows),
                n=len(rows), median_latency_ms=statistics.median(r['latency_ms'] for r in rows),
                run_id='dev:'+digest([r['key'] for r in rows]), configuration_hash=digest(manifest(study,tasks)))
        calibrated.append(facts_for(model,study.facts).model_copy(update={'measurements':measurements}))
    return study.model_copy(update={'facts':FactsCatalog(models=tuple(calibrated))})


def interval(values, seed=1729):
    rng = random.Random(seed)
    samples = sorted(statistics.mean(rng.choices(values, k=len(values))) for _ in range(1000))
    return [samples[24], samples[974]]


def report(study, tasks, raw, mode, registration):
    verify_registration(study,tasks,registration)
    from app.domain.catalog import facts_for
    index = select_records(study,tasks,raw,mode)
    test = [t for t in tasks if t.split == 'test']
    if any((t.id,m.id) not in index for t in test for m in study.registry.capabilities):
        raise ValueError('Incomplete test matrix: resume recording before reporting')
    policies = list(dict.fromkeys([*study.policies, *['always:'+m.id for m in study.registry.capabilities]]))
    output, scores = [], {}
    for policy in policies:
        outcomes, costs, latencies, categories = [], [], [], {}
        failures = 0
        for task in test:
            # Evaluation is about generated text, not provider JSON-mode support. Explicit needs are absent here.
            context = make_context(task.prompt,study.preference,{m.provider_key for m in study.registry.capabilities},
                RoutingOptions(max_output_tokens=study.max_output_tokens), mode)
            decision = route_policy(context, study.registry, study.facts, policy)
            chosen = decision['selected_capability_id']
            row = index.get((task.id,chosen))
            result = row.get('result') if row else None
            passed = bool(result and grade(task,result['text']))
            outcomes.append(int(passed)); categories.setdefault(task.category,[]).append(int(passed))
            failures += int(not result)
            if row: latencies.append(row['latency_ms'])
            if result:
                model = next(m for m in study.registry.capabilities if m.id==chosen)
                usage = result['usage']
                costs.append(facts_for(model,study.facts).estimate(usage.get('input_tokens'), usage.get('output_tokens')))
            else: costs.append(None)
        scores[policy] = outcomes
        output.append({'policy':policy, 'n':len(test), 'accuracy':statistics.mean(outcomes), 'accuracy_ci95':interval(outcomes,study.seed),
            'failures':failures, 'known_cost_count':sum(c is not None for c in costs),
            'estimated_total_usd':sum(costs) if all(c is not None for c in costs) else None,
            'median_provider_latency_ms':statistics.median(latencies) if latencies else None,
            'p90_provider_latency_ms':sorted(latencies)[max(0,math.ceil(len(latencies)*.9)-1)] if latencies else None,
            'per_category':{k:{'n':len(v),'accuracy':statistics.mean(v),'ci95':interval(v,study.seed)} for k,v in categories.items()}})
    paired = []
    if 'catalog_aware' in scores:
        for policy, values in scores.items():
            if policy == 'catalog_aware': continue
            diffs = [a-b for a,b in zip(scores['catalog_aware'],values)]
            ci = interval(diffs,study.seed)
            paired.append({'against':policy,'accuracy_difference':statistics.mean(diffs),'ci95':ci,
                'conclusion':'no clear difference' if ci[0] <= 0 <= ci[1] else 'catalog higher' if ci[0]>0 else 'catalog lower'})
    return {'schema_version':'policy-report-v1','mode':mode,'research_evidence':mode=='live',
        'manifest_hash':digest(manifest(study,tasks)), 'policies':output,'paired_differences':paired,
        'classifier_accuracy':sum(make_context(t.prompt,study.preference,()).category==t.category for t in test)/len(test),
        'limitations':['Mock data is a pipeline check, never model-quality evidence.' if mode=='mock' else 'Results apply only to this task set and recorded model configurations.',
            'One recorded output per task/model; intervals describe task variation, not repeated generation variation.',
            'Provider durations are reused offline; no end-to-end fallback or outage claims.',
            'Costs are list-price estimates; missing usage/prices stay unknown. Local API charges exclude hardware and energy.',
            'Simple synthetic tasks and small category samples limit generalization.']}


def write_report(value, directory):
    directory = Path(directory); directory.mkdir(parents=True,exist_ok=True)
    (directory/'report.json').write_text(json.dumps(value,indent=2))
    with (directory/'policies.csv').open('w') as file:
        writer = csv.DictWriter(file,fieldnames=['policy','n','accuracy','failures','estimated_total_usd','median_provider_latency_ms'])
        writer.writeheader(); writer.writerows({k:r[k] for k in writer.fieldnames} for r in value['policies'])
    # Dependency-free standalone SVG, generated exclusively from recorded outcomes.
    from html import escape
    bars = []
    for i,row in enumerate(value['policies']):
        y=50+i*36
        bars.append(f'<text x="12" y="{y+15}">{escape(row["policy"])}</text><rect x="240" y="{y}" width="{row["accuracy"]*400:.1f}" height="22" fill="#656d35"/><text x="660" y="{y+15}">{row["accuracy"]:.1%}</text>')
    (directory/'accuracy.svg').write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="760" height="{90+36*len(bars)}"><rect width="100%" height="100%" fill="#faf8ee"/><g font-family="sans-serif" font-size="14"><text x="12" y="25">{escape(value["mode"])} recorded-output accuracy (not live routing latency)</text>'+''.join(bars)+'</g></svg>')
