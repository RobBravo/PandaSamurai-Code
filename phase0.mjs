import assert from 'node:assert/strict';
import { execFile } from 'node:child_process';
import { createHash } from 'node:crypto';
import { cpus, freemem, release, totalmem } from 'node:os';
import { promisify } from 'node:util';

const endpoint = 'http://127.0.0.1:11434';
const model = 'qwen3.5:9b';
const run = promisify(execFile);
const toolName = 'read_fixture';
const fixtureId = 'synthetic-01';
const fixtureValue = 'VIOLET-7319';
function parseArgs(argv) {
  if (argv.length === 0) return false;
  if (argv.length === 1 && argv[0] === '--think') return true;
  throw new Error(`Argumento desconocido. Uso: node phase0.mjs [--think]`);
}

const tools = [{
  type: 'function',
  function: {
    name: toolName,
    description: 'Read the value of a synthetic fixture by ID.',
    parameters: {
      type: 'object',
      properties: { id: { type: 'string' } },
      required: ['id'],
      additionalProperties: false,
    },
  },
}];

function emit(record) {
  console.log(JSON.stringify({ timestamp: new Date().toISOString(), ...record }));
}

async function request(path, body, signal = AbortSignal.timeout(5000)) {
  try {
    const response = await fetch(endpoint + path, {
      method: body === undefined ? 'GET' : 'POST',
      headers: body === undefined ? undefined : { 'content-type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
      redirect: 'error',
      signal,
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return await response.json();
  } catch (error) {
    throw new Error(`${path}: ${error.cause?.code ?? error.message}`, { cause: error });
  }
}

async function sample() {
  const ramUsedBytes = totalmem() - freemem();
  try {
    const { stdout } = await run('nvidia-smi', [
      '--id=0',
      '--query-gpu=name,driver_version,memory.total,memory.used',
      '--format=csv,noheader,nounits',
    ], { timeout: 2000, windowsHide: true });
    const [gpu, driver, total, used] = stdout.trim().split(/,\s*/);
    assert.ok(gpu && driver && /^\d+$/.test(total) && /^\d+$/.test(used));
    return { ramUsedBytes, gpu, driver, vramTotalMiB: Number(total), vramUsedMiB: Number(used) };
  } catch (error) {
    return { ramUsedBytes, vramUsedMiB: null, gpuSampleError: String(error.code ?? error.message) };
  }
}

function exactReply(message, expected) {
  assert.equal(message.content?.trim(), expected);
  assert.ok(!message.tool_calls?.length, 'La respuesta final solicitó otra herramienta');
}

async function profile(numCtx, digest, think) {
  const baseline = await sample();
  let peakRamUsedBytes = baseline.ramUsedBytes;
  let peakVramUsedMiB = baseline.vramUsedMiB;
  let profileVramSamples = 0;
  let pending;
  function track(reading) {
    peakRamUsedBytes = Math.max(peakRamUsedBytes, reading.ramUsedBytes);
    if (reading.vramUsedMiB !== null) {
      profileVramSamples++;
      peakVramUsedMiB = Math.max(peakVramUsedMiB, reading.vramUsedMiB);
    }
  }
  const timer = setInterval(() => {
    pending ??= sample().then(track).finally(() => { pending = undefined; });
  }, 1000);

  const options = { num_ctx: numCtx, num_predict: 1024, temperature: 0, seed: 42 };
  const signal = AbortSignal.timeout(300000);
  const started = performance.now();
  const calls = [];
  async function chat(step, messages, declaredTools) {
    const reply = await request('/api/chat', {
      model, messages, tools: declaredTools, stream: false, think,
      keep_alive: '2m', options,
    }, signal);
    calls.push({
      step, doneReason: reply.done_reason ?? null, durationNs: reply.total_duration ?? null,
      loadDurationNs: reply.load_duration ?? null, promptTokens: reply.prompt_eval_count ?? null,
      generatedTokens: reply.eval_count ?? null, firstTokenMs: null,
    });
    assert.equal(reply.done, true);
    assert.equal(reply.done_reason, 'stop');
    assert.equal(reply.message?.role, 'assistant');
    return reply.message;
  }

  let record;
  try {
    const greeting = { role: 'user', content: 'Reply with exactly this text: CHAT-OK' };
    exactReply(await chat('chat', [greeting]), 'CHAT-OK');

    const prompt = { role: 'user', content: `Call ${toolName} with id ${fixtureId}. Then reply with the returned value only.` };
    const assistant = await chat('tool_call', [prompt], tools);
    assert.equal(assistant.tool_calls?.length, 1,
      'El modelo no devolvio una llamada de herramienta nativa');
    const call = assistant.tool_calls[0];
    assert.equal(call.function?.name, toolName);
    assert.deepEqual(call.function.arguments, { id: fixtureId });
    const result = { role: 'tool', tool_name: toolName, content: fixtureValue };
    exactReply(await chat('tool_result', [prompt, assistant, result], tools), fixtureValue);

    const status = await request('/api/ps', undefined, signal);
    const loaded = status.models.find((entry) => entry.digest === digest);
    assert.ok(loaded, 'El digest esperado no aparece en /api/ps');
    assert.equal(loaded.context_length, numCtx, 'Ollama cargó otro tamaño de contexto');
    assert.ok(Number.isFinite(loaded.size) && Number.isFinite(loaded.size_vram));
    track(await sample());
    assert.ok(profileVramSamples > 0, 'Sin muestras de VRAM durante el perfil');
    record = { result: 'passed', contextLoaded: loaded.context_length, modelLoadedBytes: loaded.size,
      modelVramBytes: loaded.size_vram };
  } catch (error) {
    record = { result: 'failed', error: error.message };
    process.exitCode = 1;
  } finally {
    const durationMs = Math.round(performance.now() - started);
    clearInterval(timer);
    await pending;
    emit({ event: 'profile', model, digest, options, think, durationMs, calls, baseline,
      peakRamUsedBytes, peakVramUsedMiB, profileVramSamples, ...record });
  }
}

async function main() {
  const think = parseArgs(process.argv.slice(2));
  emit({ event: 'environment', endpoint, model, node: process.version, os: release(),
    cpu: cpus()[0]?.model, totalRamBytes: totalmem(), think, baseline: await sample() });
  const version = await request('/api/version');
  assert.match(version.version ?? '', /\S/);
  const tags = await request('/api/tags');
  const installed = tags.models.find((entry) => entry.name === model);
  assert.ok(installed, `${model} no aparece en /api/tags`);
  assert.match(installed.digest ?? '', /^(?:sha256:)?[a-f0-9]{64}$/i);
  const details = await request('/api/show', { model });
  assert.match(details.details?.quantization_level ?? '', /\S/);
  assert.match(details.template ?? '', /\S/);
  emit({ event: 'identity', model, ollama: version.version, digest: installed.digest,
    quantization: details.details.quantization_level,
    templateSha256: createHash('sha256').update(details.template).digest('hex'),
    modelParameters: details.parameters ?? null });
  for (const numCtx of [4096, 8192]) await profile(numCtx, installed.digest, think);
}

main().catch((error) => {
  emit({ event: 'preflight', result: 'blocked', error: error.message });
  process.exitCode = 1;
});
