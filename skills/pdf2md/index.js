/**
 * pdf2md DSH bundle.
 *
 * Registers the bundled skill (skills/pdf2md/SKILL.md) into the harness skill
 * catalog, so the agent sees it without the user copying anything by hand.
 *
 * The skill body is read at registration time. A user skill of the same name in
 * ~/.dsh/skills or in the project still wins: this registration is a runtime
 * entry, which ranks below project and user entries.
 */
import { existsSync, readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = dirname(fileURLToPath(import.meta.url))
// The bundle *is* the skill directory: index.js sits beside SKILL.md.
const SKILL_DIR = ROOT
const SKILL_FILE = join(SKILL_DIR, 'SKILL.md')

/** Split YAML frontmatter from the Markdown body. */
function parseSkill(text) {
  const match = text.match(/^---\r?\n([\s\S]*?)\r?\n---\r?\n?/)
  if (!match) return null

  // Only the flat `key: value` fields this skill needs; not a YAML parser.
  const fields = new Map()
  for (const line of match[1].split(/\r?\n/)) {
    const hit = line.match(/^([A-Za-z][\w-]*):\s*(.*)$/)
    if (!hit) continue
    const [, key, rawValue] = hit
    fields.set(key, rawValue.trim().replace(/^(["'])(.*)\1$/, '$2').trim())
  }

  const name = fields.get('name')
  const description = fields.get('description')
  if (!name || !description) return null
  return { name, description, body: text.slice(match[0].length) }
}

export const inject = ['skills']

export function apply(ctx) {
  if (!existsSync(SKILL_FILE)) {
    ctx.logger?.warn?.(`pdf2md: skill file missing at ${SKILL_FILE}`)
    return
  }

  const skill = parseSkill(readFileSync(SKILL_FILE, 'utf8'))
  if (!skill) {
    ctx.logger?.warn?.(`pdf2md: ${SKILL_FILE} has no usable frontmatter`)
    return
  }

  ctx.effect(() =>
    ctx.skills.register({
      name: skill.name,
      description: skill.description,
      content: skill.body,
      path: SKILL_FILE,
      source: 'bundled',
      provider: 'pdf2md',
      resourceBase: { kind: 'directory', path: SKILL_DIR },
      invocation: { modelInvocable: true, userInvocable: true },
    }),
  )
}
