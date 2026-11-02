// ctx-guard — 메인 세션이 위임할 일을 떠안아 컨텍스트를 채우지 않게 한다.
//
//   이미지 가드  메인 세션의 이미지 Read 가 세션당 IMAGE_LIMIT 장을 넘으면 deny — 서브에이전트에 맡기라고 알린다
//   사용량 안내  프롬프트마다 엔진의 컨텍스트 사용률(%)을 보고 WARN_AT 이상이면 위임 안내, HANDOFF_AT 이상이면
//               「작업 요약을 남기고 새 세션으로」 안내를 모델에게 붙인다 + 사람에게 toast 를 세션당 한 번
//
// 지키는 것 (엔진 타입 2.1.316 · Phase 1b 실증)
// - 결과에 systemMessage 는 없다 → 사람에게는 $.ui.toast, 모델에게는 prompt.submit 의 context.
// - { drop } 은 프롬프트를 막는다 → 쓰지 않는다. 이 mod 는 안내용이라 프롬프트를 막지 않는다.
// - 훅이 throw 하면 엔진이 그 훅을 건너뛴다(fail-open). .catch 로 deny 하지 않는다.
// - 사용률은 $.session.usage() 의 context.percent(엔진이 계산한 0~100) — 창 크기를 가정하지 않는다.
//   인자 없이 부른다(breakdown 을 주면 토큰 계산 API 를 호출한다).
// - 대화형(REPL)에서만 동작한다. `claude -p` · SDK 는 위임 안내를 읽을 사람이 없다.
import type { Register } from 'claude-code'

// --- 바꿔 쓰는 값 (README 「어떻게 쓰나」 참고) ---------------------------------------------
const IMAGE_LIMIT = 3 // 메인 세션에서 허용하는 이미지 Read 장수(세션당)
const WARN_AT = 50 // 이 % 이상이면 위임 안내
const HANDOFF_AT = 70 // 이 % 이상이면 새 세션 안내 + toast(세션당 1회)
const IMAGE_EXT = /\.(png|jpe?g|gif|webp|bmp)$/i
// ------------------------------------------------------------------------------------------

const TAG = '[ctx-guard]'

const denyText = () =>
  `${TAG} 메인 세션 이미지 Read ${IMAGE_LIMIT}장 초과. 이미지 검수는 Agent(서브에이전트)에 위임하고 판정 · 결론만 받으세요 — ` +
  '메인 세션이 읽은 이미지는 대화가 끝날 때까지 컨텍스트에 남습니다. 사용자가 이 이미지를 직접 봐 달라고 한 경우라면 ' +
  '그렇게 설명하고 서브에이전트 요약으로 대신하세요.'

const warnText = (pct: number) =>
  `${TAG} 컨텍스트 ${pct}% 사용. 이미지 검수 · 여러 번 반복하는 탐색(ls · grep · 파일 읽기 반복)은 ` +
  'Agent(서브에이전트)에 위임하고 결론만 받으세요. 명령 출력은 head · grep 으로 잘라 받으세요.'

const handoffText = (pct: number) =>
  `${TAG} 핸드오프 권장 — 컨텍스트 ${pct}% 사용. 이번 응답에서 사용자에게, 지금까지의 작업 요약(한 일 · 결정 · 남은 일)을 ` +
  '파일로 남긴 뒤 새 세션(/clear)에서 그 파일을 읽고 이어가길 권하세요. 계속한다면 이미지 검수 · 반복 탐색은 ' +
  'Agent 에 위임하고 결론만 받으세요.'

const toastText = (pct: number) => `ctx-guard: 컨텍스트 ${pct}% — 작업 요약을 남기고 새 세션(/clear)으로 옮기길 권합니다`

export const register: Register = on => {
  // 이 프로세스가 대화형인지. session.start 는 프로세스 시작 때 한 번 온다.
  // mod 를 세션 중간에 다시 불러와(/reload-plugins) 아직 모르면 대화형으로 본다 — 다시 불러오기는 REPL 에서만 한다.
  let interactive: boolean | undefined
  const images = new Map<string, number>() // 세션 id → 메인 세션이 읽은 이미지 장수
  const toasted = new Set<string>() // HANDOFF_AT toast 를 이미 띄운 세션 id

  on('session.start', async ($, e, next) => {
    interactive = e.isInteractive
    images.clear()
    toasted.clear()
    return next(e)
  })

  on('tool.call', { tool: 'Read' }, async ($, e, next) => {
    if (interactive === false || e.agentId || !IMAGE_EXT.test(e.file_path)) return next(e)
    const sid = await $.session.id()
    const n = images.get(sid) ?? 0
    if (n >= IMAGE_LIMIT) return { deny: denyText() }
    images.set(sid, n + 1)
    return next(e)
  })

  on('prompt.submit', async ($, e, next) => {
    if (interactive === false || e.command || e.isMeta || e.origin?.kind === 'plugin') return next(e)
    const { context } = await $.session.usage()
    const pct = context.percent
    if (pct === undefined || pct < WARN_AT) return next(e)
    if (pct < HANDOFF_AT) return next({ ...e, context: [...(e.context ?? []), warnText(pct)] })
    const sid = await $.session.id()
    if (!toasted.has(sid)) {
      toasted.add(sid)
      $.ui.toast(toastText(pct))
    }
    return next({ ...e, context: [...(e.context ?? []), handoffText(pct)] })
  })
}
