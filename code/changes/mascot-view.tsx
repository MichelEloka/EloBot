import { createEffect, onCleanup, Show } from "solid-js"
import { useKeyboard } from "@opentui/solid"
import type { MouseEvent } from "@opentui/core"
import { useConfig } from "../config"
import { useLocal } from "../context/local"
import { useTheme, useThemes } from "../context/theme"
import { useTerminalDimensions } from "../util/terminal-dimensions"
import { FULL_WIDTH, mascot, MascotRenderable, SHORT_WIDTH } from "./mascot"

/** The large logo of the home screen: the robot and the name, the name alone, or one line, by width. */
export function HomeLogo() {
  const config = useConfig().data
  const themes = useThemes()
  const theme = useTheme()
  const local = useLocal()
  const dimensions = useTerminalDimensions()
  const room = () => dimensions().width - 4
  const moving = () => config.animations ?? true

  // It looks down while someone writes, and searches until the models are there.
  useKeyboard(() => mascot.type())
  createEffect(() => {
    const ready = local.model.ready && local.model.catalogReady
    if (ready && mascot.loading) mascot.cheer()
    mascot.loading = !ready
  })
  onCleanup(() => (mascot.loading = false))

  return (
    <Show when={dimensions().height >= 16}>
      <Show
        when={room() >= SHORT_WIDTH}
        fallback={
          <box flexDirection="row" gap={1}>
            <elobot_face moving={moving()} />
            <text fg={theme.text.base}>
              <span style={{ fg: theme.text.action.primary.selected, bold: true }}>Elo</span>
              <b>Bot</b>
            </text>
          </box>
        }
      >
        <elobot_mascot
          moving={moving()}
          mode={themes.mode()}
          short={room() < FULL_WIDTH}
          onMouseDown={function (this: MascotRenderable, event: MouseEvent) {
            mascot.click(event.x - this.screenX + this.shift, event.y - this.screenY)
          }}
        />
      </Show>
    </Show>
  )
}

/** The small face beside the name in sessions: amber and searching while the model works. */
export function SessionFace(props: { busy: boolean }) {
  const config = useConfig().data
  const theme = useTheme()
  let worked = false
  createEffect(() => {
    if (worked && !props.busy) mascot.cheer()
    worked = props.busy
    mascot.loading = props.busy
  })
  onCleanup(() => (mascot.loading = false))
  return (
    <box flexDirection="row" gap={1} flexShrink={0} onMouseDown={() => mascot.click(0, 0)}>
      <elobot_face moving={config.animations ?? true} />
      <text fg={theme.text.muted}>
        <span style={{ fg: theme.text.action.primary.selected, bold: true }}>Elo</span>
        <span style={{ fg: theme.text.base, bold: true }}>Bot</span> Code
      </text>
    </box>
  )
}
