// my-mod-tip — mod형 팁 뼈대. 복사한 뒤 예제 훅을 팁의 동작으로 바꾼다.
//
// 지켜야 할 것 (Phase 1b 실증 · 엔진 타입 2.1.316 기준)
// - 결과에 systemMessage 는 없다. 사람에게 보이는 표시는 $.ui.toast, 모델에게 줄 안내는 prompt.submit 의 context 로.
// - { drop } 은 프롬프트를 막는다 — 경고 용도로 쓰지 않는다.
// - 훅이 throw 하면 엔진은 그 훅을 건너뛰고 원래 동작을 그대로 한다(fail-open).
// - session.start 의 e.isInteractive 는 대화형(REPL) true, `claude -p` · SDK false.
import type { Register } from 'claude-code'

const NAME = 'my-mod-tip'

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const started = await next(e)
    if (e.isInteractive) $.ui.toast(`${NAME}: loaded`)
    return started
  })
}
