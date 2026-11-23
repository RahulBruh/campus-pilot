import { Fragment, type ReactNode } from 'react'

/** Minimal, safe markdown: paragraphs, bullet/numbered lists, headings, **bold**, *italic*, `code`, and [n] citations.
 * Renders React nodes only (no dangerouslySetInnerHTML), so model output can't inject HTML. */
function inline(text: string, onCite: (n: number) => void, valid: Set<number>, key: string): ReactNode[] {
  const out: ReactNode[] = []
  const re = /(\\[*_`[\]\\]|\*\*(?:\\.|[^*\\])+\*\*|\*(?![\s*])(?:\\.|[^*\\])+\*|`[^`]+`|\[\d{1,2}\])/g
  const unescape = (s: string) => s.replace(/\\([*_`[\]\\])/g, '$1')
  let last = 0
  let i = 0
  for (const m of text.matchAll(re)) {
    if (m.index! > last) out.push(text.slice(last, m.index))
    const t = m[0]
    const k = `${key}-${i++}`
    if (t.startsWith('\\')) out.push(t.slice(1))
    else if (t.startsWith('**')) out.push(<strong key={k} className="font-semibold text-white">{unescape(t.slice(2, -2))}</strong>)
    else if (t.startsWith('`')) out.push(<code key={k}>{t.slice(1, -1)}</code>)
    else if (t.startsWith('[')) {
      const n = Number(t.slice(1, -1))
      out.push(
        valid.has(n) ? (
          <button key={k} onClick={() => onCite(n)} className="mx-0.5 text-sky-400 underline decoration-sky-400/50 underline-offset-2 hover:text-sky-300">
            Source {n}
          </button>
        ) : (
          <Fragment key={k}>{t}</Fragment>
        ),
      )
    } else out.push(<em key={k}>{unescape(t.slice(1, -1))}</em>)
    last = m.index! + t.length
  }
  if (last < text.length) out.push(text.slice(last))
  return out
}

export function Markdown({ text, onCite, citations }: { text: string; onCite: (n: number) => void; citations: number[] }) {
  const valid = new Set(citations)
  const blocks: ReactNode[] = []
  const lines = text.split('\n')
  let list: { ordered: boolean; items: string[] } | null = null
  let para: string[] = []
  const flushPara = () => {
    if (para.length) blocks.push(<p key={`p${blocks.length}`}>{inline(para.join(' '), onCite, valid, `p${blocks.length}`)}</p>)
    para = []
  }
  const flushList = () => {
    if (!list) return
    const items = list.items.map((it, i) => <li key={i}>{inline(it, onCite, valid, `l${blocks.length}-${i}`)}</li>)
    blocks.push(list.ordered ? <ol key={`o${blocks.length}`}>{items}</ol> : <ul key={`u${blocks.length}`}>{items}</ul>)
    list = null
  }
  for (const raw of lines) {
    const line = raw.trimEnd()
    const bullet = line.match(/^\s*[-*•]\s+(.*)$/)
    const num = line.match(/^\s*\d+[.)]\s+(.*)$/)
    const heading = line.match(/^#{1,4}\s+(.*)$/)
    if (bullet || num) {
      flushPara()
      const ordered = !!num
      if (list && list.ordered !== ordered) flushList()
      if (!list) list = { ordered, items: [] }
      list.items.push((bullet ?? num)![1])
    } else if (heading) {
      flushPara()
      flushList()
      blocks.push(<h4 key={`h${blocks.length}`}>{inline(heading[1], onCite, valid, `h${blocks.length}`)}</h4>)
    } else if (!line.trim()) {
      flushPara()
      flushList()
    } else {
      flushList()
      para.push(line)
    }
  }
  flushPara()
  flushList()
  return <div className="prose-chat">{blocks}</div>
}
