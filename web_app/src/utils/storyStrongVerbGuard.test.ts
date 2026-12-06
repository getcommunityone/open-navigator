import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs'
import { join, relative } from 'node:path'
import { fileURLToPath } from 'node:url'
import { describe, expect, it } from 'vitest'

// #1714: A story headline containing "hates" or "loves" may only be produced by
// positionTemplate() in storyCaption.ts (gated on isStrongLean). This guard fails if
// any other source file introduces a fixed or ungated "hates" / "loves" headline, or if
// storyCaption.ts emits copy.hates / copy.loves outside positionTemplate().

const SRC_ROOT = fileURLToPath(new URL('..', import.meta.url))
const STORY_CAPTION_PATH = fileURLToPath(new URL('./storyCaption.ts', import.meta.url))

function listSourceFiles(dir: string): string[] {
  const out: string[] = []
  for (const name of readdirSync(dir)) {
    const full = join(dir, name)
    if (statSync(full).isDirectory()) {
      out.push(...listSourceFiles(full))
    } else if (/\.(?:ts|tsx)$/.test(name) && !/\.test\.(?:ts|tsx)$/.test(name)) {
      out.push(full)
    }
  }
  return out
}

/** Strip block and line comments so prose comments don't trigger string-literal checks. */
function stripComments(code: string): string {
  return code
    .replace(/\/\*[\s\S]*?\*\//g, '')
    .replace(/(^|[^:\\])\/\/.*$/gm, '$1')
}

describe('strong-verb headline guard (#1714)', () => {
  it('removed the dead storyConclusion / useStoryConclusion path', () => {
    expect(existsSync(join(SRC_ROOT, 'components/stance/useStoryConclusion.ts'))).toBe(false)
    const dataStory = readFileSync(join(SRC_ROOT, 'utils/dataStory.ts'), 'utf8')
    expect(dataStory).not.toContain('storyConclusion')
    expect(dataStory).not.toMatch(/America hates/i)
  })

  it('only emits copy.hates / copy.loves into a headline template inside positionTemplate via isStrongLean', () => {
    const src = readFileSync(STORY_CAPTION_PATH, 'utf8')
    const fnMatch = src.match(/function positionTemplate\([\s\S]*?\n\}/)
    expect(fnMatch).not.toBeNull()
    const fnBody = fnMatch![0]
    expect(fnBody).toContain('if (isStrongLean(v) && v.side === \'against\' && copy.hates)')
    expect(fnBody).toContain('if (isStrongLean(v) && v.side === \'for\' && copy.loves)')

    // Outside positionTemplate, storyCaption.ts must not interpolate copy.hates / copy.loves into a template array.
    const outside = stripComments(src.replace(fnBody, ''))
    expect(outside).not.toMatch(/\[\s*[^[\]]*(?:\$\{copy\.(?:hates|loves)\}|['"`]\s*(?:hates|loves)\s*['"`])/)
  })

  it('has no non-test source file outside storyCaption.ts producing a "hates" or "loves" headline', () => {
    const offenders: string[] = []
    for (const file of listSourceFiles(SRC_ROOT)) {
      const rel = relative(SRC_ROOT, file)
      if (rel === 'utils/storyCaption.ts' || rel === 'lib/api.types.ts') continue
      const stripped = stripComments(readFileSync(file, 'utf8'))
      // Match any quoted string or template literal containing standalone word "hates" or "loves".
      const strings = stripped.match(/(?:'[^'\n]*'|"[^"\n]*"|`[^`]*`)/g) ?? []
      for (const literal of strings) {
        if (/\b(?:hates|loves)\b/i.test(literal)) {
          offenders.push(`${rel}: ${literal}`)
        }
      }
    }
    expect(offenders).toEqual([])
  })
})
