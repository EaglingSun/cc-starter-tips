// ctx-guard 시험 — `claude plugin test tips/ctx-guard` 로 돈다.
//
// 테스트의 on(...) 은 모든 플러그인 아래에서 엔진 역할을 한다(대역).
// - session.usage 대역이 mod 의 $.session.usage() 를 대신 답한다(Phase 1b 실증 P1).
// - 대역이 없는 이벤트는 "no implementation for <event>" 로 실패하고, 그 훅은 건너뛰어진다(fail-open).
// - 도구 호출의 deny 결과는 { deny: "…" } 그대로 돌아온다(Phase 1b 실증 P4).
import { expect, test } from 'claude-code/testing'
import type { Engine } from 'claude-code/testing'
import type { On } from 'claude-code'

type World = {
  toasts: string[]
  contexts: (readonly string[] | undefined)[]
  sid: { value: string }
}

type Boot = { percent?: number; usage?: false; isInteractive?: boolean }

async function boot($: Engine, on: On, opt: Boot = {}): Promise<World> {
  const world: World = { toasts: [], contexts: [], sid: { value: 's1' } }
  on('session.start', (_, e) => ({ cwd: e.cwd }) as never)
  on('session.id', () => ({ value: world.sid.value }) as never)
  if (opt.usage !== false) {
    const context = opt.percent === undefined ? { window: 200000 } : { percent: opt.percent, window: 200000, tokens: opt.percent * 2000 }
    on('session.usage', () => ({ value: { startedAt: 0, rateLimits: [], context } }) as never)
  }
  on('tool.call', () => ({ result: 'x', text: 'x' }))
  on('ui.toast', (_, e) => {
    world.toasts.push(e.text)
    return { value: undefined }
  })
  on('prompt.submit', (_, e) => {
    world.contexts.push(e.context)
    return { drop: 'test' }
  })
  await $.session.start({ cwd: '/', surface: opt.isInteractive === false ? null : 'terminal', isInteractive: opt.isInteractive ?? true } as never)
  return world
}

const read = ($: Engine, file_path: string, agentId?: string) =>
  $.tool.call((agentId ? { tool: 'Read', file_path, agentId } : { tool: 'Read', file_path }) as never) as Promise<{ text?: string; deny?: string }>

const typed = (text: string, extra: Record<string, unknown> = {}) => ({ text, origin: { kind: 'composer' }, ...extra }) as never

async function readImages($: Engine, n: number, agentId?: string, ext = 'png') {
  const out = []
  for (let i = 1; i <= n; i++) out.push(await read($, `/w/shot${i}.${ext}`, agentId))
  return out
}

// --- 이미지 가드 -------------------------------------------------------------------------

test('이미지: 메인 세션은 3장까지 통과하고 4장째부터 deny', async ($, on) => {
  await boot($, on)
  const r = await readImages($, 5)
  expect(r.slice(0, 3).map(x => x.text)).toEqual(['x', 'x', 'x'])
  expect(r[3].deny).toMatch(/^\[ctx-guard\] 메인 세션 이미지 Read 3장 초과/)
  expect(r[3].deny).toContain('Agent')
  expect(r[4].deny).toMatch(/^\[ctx-guard\]/)
})

test('이미지: 서브에이전트(agentId) Read 는 막지도 세지도 않는다', async ($, on) => {
  await boot($, on)
  const sub = await readImages($, 5, 'a1')
  expect(sub.map(x => x.text)).toEqual(['x', 'x', 'x', 'x', 'x'])
  const main = await readImages($, 4)
  expect(main.slice(0, 3).map(x => x.text)).toEqual(['x', 'x', 'x'])
  expect(main[3].deny).toBeDefined()
})

test('이미지: 텍스트 파일은 막지도 세지도 않는다', async ($, on) => {
  await boot($, on)
  for (const f of ['/w/a.ts', '/w/b.md', '/w/c.json', '/w/png.txt', '/w/d.svg']) expect((await read($, f)).text).toBe('x')
  const main = await readImages($, 4)
  expect(main.slice(0, 3).map(x => x.text)).toEqual(['x', 'x', 'x'])
  expect(main[3].deny).toBeDefined()
})

test('이미지: 확장자 대소문자 · 6종(png jpg jpeg gif webp bmp)을 모두 센다', async ($, on) => {
  await boot($, on)
  const r = []
  for (const f of ['/w/a.PNG', '/w/b.JpEg', '/w/c.gif', '/w/d.webp', '/w/e.BMP', '/w/f.jpg']) r.push(await read($, f))
  expect(r.map(x => (x.deny ? 'deny' : x.text))).toEqual(['x', 'x', 'x', 'deny', 'deny', 'deny'])
})

test('이미지: 세션 id 가 바뀌면(/clear 등) 새로 센다', async ($, on) => {
  const world = await boot($, on)
  const first = await readImages($, 4)
  expect(first[3].deny).toBeDefined()
  world.sid.value = 's2'
  const second = await readImages($, 4)
  expect(second.slice(0, 3).map(x => x.text)).toEqual(['x', 'x', 'x'])
  expect(second[3].deny).toBeDefined()
})

// --- 사용량 안내 -------------------------------------------------------------------------

test('사용량: 49% 는 아무것도 붙이지 않는다', async ($, on) => {
  const world = await boot($, on, { percent: 49 })
  await $.prompt.submit(typed('hello'))
  expect(world.contexts).toEqual([undefined])
  expect(world.toasts).toEqual([])
})

test('사용량: 50% 는 위임 안내를 붙이고 toast 는 없다', async ($, on) => {
  const world = await boot($, on, { percent: 50 })
  await $.prompt.submit(typed('hello'))
  expect(world.contexts).toHaveLength(1)
  expect(world.contexts[0]).toHaveLength(1)
  expect(world.contexts[0]?.[0]).toMatch(/^\[ctx-guard\] 컨텍스트 50% 사용/)
  expect(world.contexts[0]?.[0]).toContain('위임')
  expect(world.toasts).toEqual([])
})

test('사용량: 69% 는 아직 위임 안내(핸드오프 아님)', async ($, on) => {
  const world = await boot($, on, { percent: 69 })
  await $.prompt.submit(typed('hello'))
  expect(world.contexts[0]?.[0]).toMatch(/^\[ctx-guard\] 컨텍스트 69% 사용/)
  expect(world.toasts).toEqual([])
})

test('사용량: 70% 는 핸드오프 안내 + toast 를 세션당 한 번만', async ($, on) => {
  const world = await boot($, on, { percent: 70 })
  await $.prompt.submit(typed('first'))
  await $.prompt.submit(typed('second'))
  expect(world.contexts).toHaveLength(2)
  for (const c of world.contexts) {
    expect(c).toHaveLength(1)
    expect(c?.[0]).toMatch(/^\[ctx-guard\] 핸드오프 권장 — 컨텍스트 70% 사용/)
    expect(c?.[0]).toContain('/clear')
  }
  expect(world.toasts).toHaveLength(1)
  expect(world.toasts[0]).toMatch(/^ctx-guard: 컨텍스트 70%/)
  world.sid.value = 's2'
  await $.prompt.submit(typed('third'))
  expect(world.toasts).toHaveLength(2)
})

test('사용량: percent 가 비어 있으면(첫 응답 전 · compact 직후) 아무것도 붙이지 않는다', async ($, on) => {
  const world = await boot($, on, {})
  await $.prompt.submit(typed('hello'))
  expect(world.contexts).toEqual([undefined])
  expect(world.toasts).toEqual([])
})

test('사용량: 다른 훅이 붙인 context 는 그대로 두고 뒤에 붙인다', async ($, on) => {
  const world = await boot($, on, { percent: 55 })
  await $.prompt.submit(typed('hello', { context: ['other'] }))
  expect(world.contexts[0]).toHaveLength(2)
  expect(world.contexts[0]?.[0]).toBe('other')
  expect(world.contexts[0]?.[1]).toMatch(/^\[ctx-guard\] 컨텍스트 55% 사용/)
})

test('사용량: 슬래시 명령 · meta · 플러그인이 보낸 프롬프트는 건드리지 않는다', async ($, on) => {
  const world = await boot($, on, { percent: 80 })
  await $.prompt.submit(typed('/compact', { command: { name: 'compact', args: '' } }))
  await $.prompt.submit(typed('note', { isMeta: true }))
  await $.prompt.submit({ text: 'from plugin', origin: { kind: 'plugin', name: 'other' } } as never)
  expect(world.contexts).toEqual([undefined, undefined, undefined])
  expect(world.toasts).toEqual([])
})

test('사용량: 엔진이 사용량을 못 주면 프롬프트는 그대로 지나간다(fail-open)', async ($, on) => {
  const world = await boot($, on, { usage: false })
  await $.prompt.submit(typed('hello'))
  expect(world.contexts).toEqual([undefined])
})

// --- 비대화형(-p · SDK) -------------------------------------------------------------------

test('비대화형(-p · SDK): 이미지도 막지 않고 안내도 붙이지 않는다', async ($, on) => {
  const world = await boot($, on, { percent: 80, isInteractive: false })
  const r = await readImages($, 5)
  expect(r.map(x => x.text)).toEqual(['x', 'x', 'x', 'x', 'x'])
  await $.prompt.submit(typed('hello'))
  expect(world.contexts).toEqual([undefined])
  expect(world.toasts).toEqual([])
})
