// my-mod-tip 시험 — `claude plugin test tips/<이름>` 으로 돈다. 복사한 뒤 예제 시험을 팁의 동작으로 바꾼다.
//
// 테스트의 on(...) 은 모든 플러그인 아래에서 엔진 역할을 한다(대역). 엔진이 답해야 하는 것은 대역이 없으면
// "no implementation for <event>" 로 실패하고, 그 훅은 건너뛰어진다(fail-open) — 아래 boot() 의 대역 3개가 기본.
import { expect, test } from 'claude-code/testing'
import type { Engine } from 'claude-code/testing'
import type { On } from 'claude-code'

type World = { toasts: string[]; contexts: (readonly string[] | undefined)[] }

async function boot($: Engine, on: On): Promise<World> {
  const world: World = { toasts: [], contexts: [] }
  on('session.start', (_, e) => ({ cwd: e.cwd }) as never)
  on('session.id', () => ({ value: 's1' }) as never)
  on('tool.call', () => ({ result: 'x', text: 'x' }))
  on('ui.toast', (_, e) => {
    world.toasts.push(e.text)
    return { value: undefined }
  })
  on('prompt.submit', (_, e) => {
    world.contexts.push(e.context)
    return { drop: 'test' }
  })
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true } as never)
  return world
}

test('예제: 대화형 세션이 시작되면 toast 를 한 번 띄운다', async ($, on) => {
  const world = await boot($, on)
  expect(world.toasts).toEqual(['my-mod-tip: loaded'])
})

test('예제: 프롬프트는 건드리지 않고 넘긴다', async ($, on) => {
  const world = await boot($, on)
  await $.prompt.submit({ text: 'hello' })
  expect(world.contexts).toEqual([undefined])
})
