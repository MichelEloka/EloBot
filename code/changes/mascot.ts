import { Renderable, RGBA, type OptimizedBuffer, type RenderableOptions, type RenderContext } from "@opentui/core"
import { extend } from "@opentui/solid"

// EloBot's robot: its eyes follow the mouse, light runs over the letters, a click makes it smile. `Mascot` works out one
// frame from the time and the mouse; the two renderables draw it large (home) and as a five-cell face (sessions).

type Color = readonly [number, number, number]
type Cell = readonly [string, Color]

const WORD = [
  "███████╗██╗      ██████╗ ██████╗  ██████╗ ████████╗",
  "██╔════╝██║     ██╔═══██╗██╔══██╗██╔═══██╗╚══██╔══╝",
  "█████╗  ██║     ██║   ██║██████╔╝██║   ██║   ██║   ",
  "██╔══╝  ██║     ██║   ██║██╔══██╗██║   ██║   ██║   ",
  "███████╗███████╗╚██████╔╝██████╔╝╚██████╔╝   ██║   ",
  "╚══════╝╚══════╝ ╚═════╝ ╚═════╝  ╚═════╝    ╚═╝   ",
]
const ROBOT = [
  "      ●      ",
  "  ╭───┴───╮  ",
  " ╢         ╟ ",
  "  │       │  ",
  "  ╰─╮ ╭───╯  ",
  "    ╰─╯      ",
]
// One character per set of lit quarters: top left 1, top right 2, bottom left 4, bottom right 8.
const QUADS = " ▘▝▀▖▌▞▛▗▚▐▜▄▙▟█"
const ROBOT_WIDTH = ROBOT[0]!.length
const WORD_WIDTH = WORD[0]!.length
const HEIGHT = WORD.length
const GAP = 2
export const FULL_WIDTH = ROBOT_WIDTH + GAP + WORD_WIDTH
export const SHORT_WIDTH = WORD_WIDTH
/** The inside of the head, in cells. */
const FACE = { x: 3, y: 2, width: 7, height: 2 }
/** Seconds without anything happening before it falls asleep. */
const SLEEPY = 50

const PALETTES = {
  dark: {
    stops: [hex("#5db2ff"), hex("#2f6bff"), hex("#1f46e0")],
    line: hex("#a9ccff"),
    eye: hex("#ffffff"),
    lit: hex("#e6f6ff"),
    lamp: [hex("#2b4e7e"), hex("#8ff0ff")],
    busy: [hex("#5a4512"), hex("#fbbf24")],
  },
  light: {
    stops: [hex("#2f7df0"), hex("#1f55e6"), hex("#1a37b8")],
    line: hex("#3a63b8"),
    eye: hex("#0d1b3a"),
    lit: hex("#7fc4ff"),
    lamp: [hex("#b9cdf0"), hex("#0a9fc4")],
    busy: [hex("#ecd9a6"), hex("#c47d00")],
  },
} as const
export type MascotMode = keyof typeof PALETTES

function hex(text: string): Color {
  return [1, 3, 5].map((at) => Number.parseInt(text.slice(at, at + 2), 16)) as unknown as Color
}

function mix(a: Color, b: Color, amount: number): Color {
  const f = Math.max(0, Math.min(1, amount))
  return a.map((value, index) => Math.round(value + (b[index]! - value) * f)) as unknown as Color
}

function shade(stops: readonly Color[], amount: number) {
  const f = Math.max(0, Math.min(1, amount)) * (stops.length - 1)
  const index = Math.min(Math.floor(f), stops.length - 2)
  return mix(stops[index]!, stops[index + 1]!, f - index)
}

const between = (low: number, high: number) => low + Math.random() * (high - low)

export class Mascot {
  /** Where it looks, from -1 to 1, easing towards `goal`. */
  private look = [0, 0]
  private goal = [0, 0]
  private pointer: { x: number; y: number } | undefined
  private seen: number
  private last: number
  private wander: number
  private blink: number
  private happy: number
  private both = false
  private waves: { x: number; y: number; at: number }[] = []
  loading = false

  constructor(private readonly clock = () => performance.now() / 1000) {
    const now = clock()
    this.seen = this.last = now
    this.wander = now + 5
    this.blink = now + 2.5
    // It arrives with a wink, as on the logo.
    this.happy = now + 1.4
  }

  /** The mouse moved to these cells, counted from the corner of the drawing. */
  point(x: number, y: number) {
    this.pointer = { x, y }
    const dx = x - (FACE.x + FACE.width / 2)
    // A cell is twice as tall as it is wide.
    const dy = (y - (FACE.y + 1)) * 2
    const far = Math.hypot(dx, dy)
    // Up close, it looks straight ahead.
    const near = Math.min(1, far / 9)
    this.goal = far > 0.5 ? [(dx / far) * near, (dy / far) * near] : [0, 0]
    this.wake()
  }

  /** Someone is writing: it looks down at the prompt. */
  type() {
    this.goal = [0.55, 1]
    this.wake()
  }

  wake() {
    const now = this.clock()
    if (now - this.seen > SLEEPY) this.blink = now
    this.seen = now
    this.wander = now + 5
  }

  click(x: number, y: number) {
    const now = this.clock()
    this.waves = [...this.waves.slice(-3), { x, y, at: now }]
    this.happy = now + 1.3
    this.both = x < ROBOT_WIDTH
    this.wake()
  }

  /** The model is ready. */
  cheer() {
    const now = this.clock()
    this.happy = now + 1.6
    this.both = true
    this.waves = [...this.waves.slice(-3), { x: FACE.x + 3, y: 0, at: now }]
    this.wake()
  }

  get asleep() {
    return !this.loading && this.clock() - this.seen > SLEEPY
  }

  /** Whether frames should follow each other closely; otherwise a few a second are enough. */
  get lively() {
    const now = this.clock()
    return (
      this.waves.length > 0 ||
      now < this.happy ||
      now - this.seen < 2 ||
      this.loading ||
      Math.hypot(this.look[0]! - this.goal[0]!, this.look[1]! - this.goal[1]!) > 0.03 ||
      Math.abs(now - this.blink) < 0.3
    )
  }

  private step() {
    const now = this.clock()
    const elapsed = Math.min(0.25, now - this.last)
    this.last = now
    if (this.loading) this.goal = [Math.sin(now * 2.4), 0.1]
    else if (now > this.wander && !this.asleep) {
      this.goal = [between(-0.9, 0.9), between(-0.6, 0.8)]
      this.wander = now + between(1.8, 4)
    }
    const ease = 1 - Math.exp(-elapsed * 14)
    this.look = this.look.map((value, index) => value + (this.goal[index]! - value) * ease)
    if (now > this.blink + 0.13) this.blink = now + between(2.2, 5.5)
    this.waves = this.waves.filter((wave) => now - wave.at < 1.6)
    return now
  }

  private eyes(now: number) {
    const rows = Array.from({ length: FACE.height }, () => Array.from({ length: FACE.width }, () => " "))
    if (this.asleep) {
      rows[1]![1] = rows[1]![5] = "‿"
      return rows
    }
    const blinking = this.blink <= now && now <= this.blink + 0.13
    // In half cells: two each way, zero to two down.
    const ox = Math.round(this.look[0]! * 2)
    const oy = Math.round(this.look[1]! + 1)
    const lit = new Map<string, number>()
    for (const [eye, x] of [3, 10].entries()) {
      if (now < this.happy && !this.loading && (this.both || eye === 1)) {
        rows[Math.min(1, oy >> 1)]![1 + 4 * eye] = "◠"
        continue
      }
      for (const y of blinking ? [oy + 1] : [oy, oy + 1]) {
        const row = Math.min(3, y)
        const key = `${row >> 1},${(x + ox) >> 1}`
        lit.set(key, (lit.get(key) ?? 0) | (1 << (((x + ox) & 1) + 2 * (row & 1))))
      }
    }
    for (const [key, bits] of lit) {
      const [row, column] = key.split(",").map(Number)
      rows[row!]![column!] = QUADS[bits]!
    }
    return rows
  }

  /** How lit a cell is, from 0 to 1: the mouse, the gleam that crosses every seven seconds, and the rings of clicks. */
  private light(x: number, y: number, now: number) {
    let f = 0
    if (this.pointer) {
      const d = (x - this.pointer.x) ** 2 + 4 * (y - this.pointer.y) ** 2
      if (d < 400) f += 0.85 * Math.exp(-d / 50) * Math.max(0, 1 - (now - this.seen) / 6)
    }
    const sweep = (now % 7) * 45 - 20
    f += 0.45 * Math.exp(-((x + y * 1.5 - sweep) ** 2) / 18)
    for (const wave of this.waves) {
      const age = now - wave.at
      f += 0.9 * Math.exp(-((Math.hypot(x - wave.x, 2 * (y - wave.y)) - age * 48) ** 2) / 14) * (1 - age / 1.6)
    }
    return Math.min(1, f)
  }

  frame(mode: MascotMode): Cell[][] {
    const now = this.step()
    const palette = PALETTES[mode]
    const eyes = this.eyes(now)
    const pulse = 0.5 + 0.5 * Math.sin(now * (this.loading ? 9 : 2.2))
    const lamp = this.loading ? palette.busy : palette.lamp
    return WORD.map((word, y) => {
      const robot = Array.from(ROBOT[y]!, (char, x): Cell => {
        if (char === "●") return [char, mix(lamp[0], lamp[1], this.asleep ? 0.25 : 0.35 + 0.65 * pulse)]
        if (y >= FACE.y && y < FACE.y + FACE.height && x >= FACE.x && x < FACE.x + FACE.width)
          return [eyes[y - FACE.y]![x - FACE.x]!, palette.eye]
        return [char, mix(palette.line, palette.lit, this.light(x, y, now))]
      })
      if (this.asleep && y === 0) robot[8 + Math.floor(now % 3)] = ["z", palette.line]
      const letters = Array.from(word, (char, index): Cell => {
        const x = ROBOT_WIDTH + GAP + index
        const base = shade(palette.stops, (index / WORD_WIDTH + y / 12) / 1.5)
        return [char, char === " " ? base : mix(base, palette.lit, this.light(x, y, now) * (char === "█" ? 1 : 0.7))]
      })
      return [...robot, ...Array.from({ length: GAP }, (): Cell => [" ", palette.line]), ...letters]
    })
  }

  /** Five cells: a head seen from close by. */
  face() {
    const now = this.step()
    if (this.asleep) return " ‿ ‿ "
    if (now < this.happy && !this.loading) return this.both ? " ◠ ◠ " : " ▌ ◠ "
    const ox = Math.round(this.look[0]! * 1.4)
    const level = Math.abs(this.look[1]!) < 0.35
    const blinking = this.blink <= now && now <= this.blink + 0.13
    const cells = [0, 0, 0, 0, 0]
    for (const x of [3, 7]) {
      const side = (x + ox) & 1
      const top = 1 << side
      const bottom = 4 << side
      cells[(x + ox) >> 1]! |= blinking ? bottom : level ? top | bottom : this.look[1]! < 0 ? top : bottom
    }
    return cells.map((bits) => QUADS[bits]).join("")
  }
}

/** The one robot of this window: every drawing of it and everything that happens to it share this. */
export const mascot = new Mascot()
const drawn = new Set<Renderable>()

/** Feed from the app's root: where the mouse is on the screen. */
export function watchMouse(x: number, y: number) {
  const node = [...drawn].find((item) => item.visible)
  if (!node) return
  const shift = node instanceof MascotRenderable ? node.shift : 0
  mascot.point(x - node.screenX + shift, y - node.screenY + (node instanceof FaceRenderable ? FACE.y : 0))
}

const colors = new Map<number, RGBA>()
function color([r, g, b]: Color) {
  const key = (r << 16) | (g << 8) | b
  const known = colors.get(key)
  if (known) return known
  if (colors.size > 4096) colors.clear()
  const value = RGBA.fromInts(r, g, b)
  colors.set(key, value)
  return value
}

type MovingOptions<T extends Renderable> = RenderableOptions<T> & { moving?: boolean; mode?: MascotMode }

abstract class Moving extends Renderable {
  protected _mode: MascotMode
  private skipped = 0

  constructor(ctx: RenderContext, options: MovingOptions<Moving>) {
    super(ctx, options)
    this._mode = options.mode ?? "dark"
    this.moving = options.moving ?? true
    drawn.add(this)
  }

  set moving(value: boolean) {
    this.animationFps = value ? 20 : undefined
    this.requestRender()
  }

  set mode(value: MascotMode) {
    this._mode = value
    this.requestRender()
  }

  protected override onAnimationTick() {
    // At rest one frame in four is enough, and asleep one a second.
    this.skipped = (this.skipped + 1) % (mascot.asleep ? 20 : 4)
    if (mascot.lively || this.skipped === 0) this.requestRender()
  }

  protected override destroySelf() {
    drawn.delete(this)
    super.destroySelf()
  }
}

const clear = RGBA.fromInts(0, 0, 0, 0)

export class MascotRenderable extends Moving {
  private _short = false

  constructor(ctx: RenderContext, options: MovingOptions<MascotRenderable> & { short?: boolean } = {}) {
    super(ctx, options as MovingOptions<Moving>)
    this._short = options.short ?? false
    this.setMeasureProvider(() => ({ width: this._short ? SHORT_WIDTH : FULL_WIDTH, height: HEIGHT }))
  }

  /** Without room for the robot, only the word is drawn. */
  set short(value: boolean) {
    if (value === this._short) return
    this._short = value
    this.invalidateIntrinsicSize()
    this.requestRender()
  }

  get shift() {
    return this._short ? ROBOT_WIDTH + GAP : 0
  }

  protected override renderSelf(buffer: OptimizedBuffer) {
    mascot.frame(this._mode).forEach((row, y) => {
      const cells = row.slice(this.shift)
      for (let start = 0; start < cells.length; ) {
        const tone = cells[start]![1]
        let end = start + 1
        while (end < cells.length && cells[end]![1].every((value, index) => value === tone[index])) end++
        const text = cells
          .slice(start, end)
          .map((cell) => cell[0])
          .join("")
        if (text.trim()) buffer.drawText(text, this.screenX + start, this.screenY + y, color(tone), clear)
        start = end
      }
    })
  }
}

const FACE_INK = RGBA.fromHex("#ffffff")
const FACE_SKIN = RGBA.fromHex("#2f6bff")
const FACE_BUSY = RGBA.fromHex("#b45309")

export class FaceRenderable extends Moving {
  constructor(ctx: RenderContext, options: MovingOptions<FaceRenderable> = {}) {
    super(ctx, options as MovingOptions<Moving>)
    this.setMeasureProvider(() => ({ width: 5, height: 1 }))
  }

  protected override renderSelf(buffer: OptimizedBuffer) {
    buffer.drawText(mascot.face(), this.screenX, this.screenY, FACE_INK, mascot.loading ? FACE_BUSY : FACE_SKIN)
  }
}

declare module "@opentui/solid" {
  interface OpenTUIComponents {
    elobot_mascot: typeof MascotRenderable
    elobot_face: typeof FaceRenderable
  }
}

extend({ elobot_mascot: MascotRenderable, elobot_face: FaceRenderable })
