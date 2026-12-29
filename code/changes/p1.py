import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).parent))
from lib import *

# ---------------------------------------------------------------- dossiers
rep("util/src/global.ts", ('const app = "opencode"', 'const app = "elobot"'))
rep("util/src/global-roots.ts",
    ('/** The XDG base directories that root opencode\'s global paths. */\nexport function roots(app: string) {\n',
     '/** The XDG base directories that root the global paths; EloBot gives one folder of its own that holds them all. */\n'
     'export function roots(app: string) {\n'
     '  const own = process.env.ELOBOT_CODE_HOME\n'
     '  if (own)\n'
     '    return {\n'
     '      data: path.join(own, "data"),\n'
     '      cache: path.join(own, "cache"),\n'
     '      config: path.join(own, "config"),\n'
     '      state: path.join(own, "state"),\n'
     '      tmp: path.join(os.tmpdir(), app),\n'
     '    }\n'))

# ---------------------------------------------------------------- noms des réglages : elobot.json(c) et .elobot/, en plus de ceux d'OpenCode
rep("core/src/config/discovery.ts",
    ('export const names = ["opencode.json", "opencode.jsonc"]',
     '// Later names win: EloBot\'s own files sit on top of the OpenCode ones a project may already have.\n'
     'export const names = ["opencode.json", "opencode.jsonc", "elobot.json", "elobot.jsonc"]\n'
     'const projectFolders = [".elobot", ".opencode"]'),
    ('[".claude", ".agents", ".opencode", ...names.toReversed()]', '[".claude", ".agents", ...projectFolders, ...names.toReversed()]'),
    ('![".agents", ".claude", ".opencode"].includes(', '![".agents", ".claude", ...projectFolders].includes('),
    ('path.basename(entry.item) === ".opencode")', 'projectFolders.includes(path.basename(entry.item)))'))
rep("core/src/config.ts", ('path.join(directory, "opencode.jsonc")', 'path.join(directory, "elobot.jsonc")'))
rep("core/src/config/plugin/source.ts",
    ('filter((root) => path.basename(root) === ".opencode")', 'filter((root) => [".opencode", ".elobot"].includes(path.basename(root)))'))
rep("core/src/plugin/plan.ts", ('path.join(global.home, ".opencode", "plan")', 'path.join(global.home, ".elobot", "plan")'))
rep("cli/src/commands/handlers/mcp/add.ts",
    ('  const candidates = [\n', '  const candidates = [\n    path.join(directory, "elobot.json"),\n    path.join(directory, "elobot.jsonc"),\n'
                                '    path.join(directory, ".elobot", "elobot.json"),\n    path.join(directory, ".elobot", "elobot.jsonc"),\n'))
rep("tui/src/plugin/discovery.ts",
    ('  const projectConfig = path.join(projectDirectory, ".opencode")\n', '  const projectConfig = [".opencode", ".elobot"].map((name) => path.join(projectDirectory, name))\n'),
    ('directory === projectConfig)', 'projectConfig.includes(directory))'))
rep("tui/src/util/config-directories.ts",
    ('ancestors(cwd).map((directory) => path.join(directory, ".opencode"))', 'ancestors(cwd).flatMap(folders)'),
    ('    .map((directory) => path.join(directory, ".opencode"))\n', '    .flatMap(folders)\n'),
    ('export function configDirectories(', '/** A project may carry OpenCode\'s folder, EloBot\'s, or both; EloBot\'s comes last and wins. */\n'
     'const folders = (directory: string) => [path.join(directory, ".opencode"), path.join(directory, ".elobot")]\n\nexport function configDirectories('))

# ---------------------------------------------------------------- le moteur EloBot, trouvé et choisi tout seul
rep("core/src/plugin/provider/local.ts",
    ('  readonly type?: "chat" | "decision"\n}',
     '  readonly type?: "chat" | "decision"\n'
     '  /** Longest answer, and longest prompt before the conversation is summed up. */\n'
     '  readonly output?: number\n  readonly input?: number\n'
     '  readonly efforts?: readonly string[]\n  readonly reasoningField?: string\n'
     '  /** Catalogs list the latest release first; a local server ranks its models with it. */\n  readonly released?: number\n}'),
    ('  readonly origin: string\n  readonly stripPathSuffix', '  readonly origin: string | (() => string)\n  /** The first answer is waited for this long, so the models are there from the start. */\n  readonly eager?: Duration.Input\n  readonly stripPathSuffix'),
    ('        const defaultOrigin = origin ?? (remote ? undefined : input.origin)\n        const source = { current: configured(yield* config.entries(), input.providerID, defaultOrigin, suffix) }\n',
     '        const defaultOrigin = () =>\n          origin ?? (remote ? undefined : typeof input.origin === "function" ? input.origin() : input.origin)\n'
     '        const source = { current: configured(yield* config.entries(), input.providerID, defaultOrigin(), suffix) }\n'),
    ('              if (typeof spec.context === "number" && spec.context > 0) model.limit.context = spec.context\n',
     '              if (typeof spec.context === "number" && spec.context > 0) model.limit.context = spec.context\n'
     '              if (spec.output) model.limit.output = spec.output\n'
     '              if (spec.input) model.limit.input = spec.input\n'
     '              if (spec.released) model.time.released = spec.released\n'
     '              if (spec.reasoningField) model.compatibility = { ...model.compatibility, reasoningField: spec.reasoningField }\n'
     '              if (spec.efforts)\n'
     '                model.variants = spec.efforts.map((effort) => ({\n'
     '                  id: Model.VariantID.make(effort),\n'
     '                  settings: { reasoningEffort: effort },\n'
     '                }))\n'),
    ('        const attempt = Effect.suspend(() => {\n          const current = source.current\n          return refresh().pipe(\n',
     '        const attempt = Effect.suspend(() => {\n          const current = source.current\n          return follow.pipe(\n            Effect.andThen(refresh()),\n'),
    ('        const discover = Effect.fn("LocalProviderPlugin.discover")',
     '        // A server that can move writes its address down: follow it before each check.\n'
     '        const follow = Effect.gen(function* () {\n'
     '          if (typeof input.origin !== "function") return\n'
     '          const next = configured(yield* config.entries(), input.providerID, defaultOrigin(), suffix)\n'
     '          if (next.baseURL !== source.current.baseURL || next.apiKey !== source.current.apiKey) source.current = next\n'
     '        })\n\n'
     '        const discover = Effect.fn("LocalProviderPlugin.discover")'),
    ('        yield* syncPolling(true)\n', '        if (input.eager) yield* attempt.pipe(Effect.timeoutOption(input.eager))\n        yield* syncPolling(true)\n'),
    ('input.providerID, defaultOrigin, suffix)\n          if (\n            next.baseURL === source', 'input.providerID, defaultOrigin(), suffix)\n          if (\n            next.baseURL === source'))
# la clé d'EloBot, quand il est ouvert aux autres appareils de la maison
rep("core/src/plugin/provider/local.ts",
    ('defaultOrigin(), suffix)', 'defaultOrigin(), suffix, input.key?.())', 3),
    ('  readonly origin: string | (() => string)\n', '  readonly origin: string | (() => string)\n  /** The key this server asks for, when the config gives none. */\n  readonly key?: () => string | undefined\n'),
    ('function configured(entries: readonly Entry[], providerID: string, origin: string | undefined, suffix: RegExp) {',
     'function configured(\n  entries: readonly Entry[],\n  providerID: string,\n  origin: string | undefined,\n  suffix: RegExp,\n  key?: string,\n) {'),
    ('typeof settings?.apiKey === "string" ? settings.apiKey : undefined', 'typeof settings?.apiKey === "string" ? settings.apiKey : key'))
new("core/src/plugin/provider/elobot.ts", '''import { readFileSync } from "node:fs"
import path from "node:path"
import { Effect, Schema } from "effect"
import { createLocalProviderPlugin } from "./local.js"

/** EloBot's own engine: the models installed on this PC, served by the local server. */
export const providerID = "elobot"

const RemoteModel = Schema.Struct({
  id: Schema.String,
  status: Schema.optional(Schema.Struct({ value: Schema.String })),
  context_length: Schema.optional(Schema.NullOr(Schema.Int)),
  architecture: Schema.optional(Schema.Struct({ input_modalities: Schema.Array(Schema.String) })),
  supported_reasoning_efforts: Schema.optional(Schema.Array(Schema.String)),
})

const Response = Schema.Struct({ data: Schema.Array(RemoteModel) })

/** EloBot's own notes sit next to this program's folder. */
function note(file: string): Record<string, unknown> {
  try {
    return JSON.parse(readFileSync(path.join(process.env.ELOBOT_CODE_HOME ?? "", "..", file), "utf8"))
  } catch {
    return {}
  }
}

/** The launcher gives the address; `elobot start` may have moved the port since, so EloBot's own note comes first. */
function origin() {
  const port = process.env.ELOBOT_CODE_HOME ? note("server.json").port : undefined
  return Number.isInteger(port) ? `http://127.0.0.1:${port}` : (process.env.ELOBOT_URL ?? "http://127.0.0.1:8081")
}

/** EloBot asks for a key once it is open to the other devices of the house. */
function key() {
  if (!process.env.ELOBOT_CODE_HOME) return undefined
  const settings = note("settings.json")
  return settings.lan && typeof settings.key === "string" ? settings.key : undefined
}

/** "qwen4-35b-a3b-gsq-rco-iq3_xxs" reads "Qwen4 35B IQ3_XXS". */
export function title(id: string) {
  const [, engine] = id.split("@")
  const bare = id.split("@")[0]!
  const quant = /-((?:i?q|sq-)\\d[a-z0-9_]*)$/i.exec(bare)?.[1]
  const size = /-(\\d+(?:\\.\\d+)?[bt])(?=-|$)/i.exec(bare)
  const name = size ? bare.slice(0, size.index) : quant ? bare.slice(0, -quant.length - 1) : bare
  return [
    name
      .split("-")
      .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
      .join(" "),
    size?.[1]?.toUpperCase(),
    quant?.toUpperCase(),
    engine && `(${engine})`,
  ]
    .filter(Boolean)
    .join(" ")
}

const efforts = new Set(["none", "low", "medium", "high", "xhigh"])

export const make = createLocalProviderPlugin({
  id: "opencode.provider.elobot",
  providerID,
  name: "EloBot",
  origin,
  key,
  eager: "2 seconds",
  discover: (client) =>
    client.getJson("/v1/models", Response).pipe(
      Effect.map((response) => {
        // The running model comes first: it is the one a new session starts with, and it needs no loading.
        const loaded = (item: (typeof response.data)[number]) => (item.status?.value === "loaded" ? 0 : 1)
        return response.data
          .filter((item) => item.id.length > 0)
          .toSorted((a, b) => loaded(a) - loaded(b) || a.id.localeCompare(b.id))
          .map((item, index) => ({ ...item, index }))
      }),
    ),
  model: (item) => {
    const context = item.context_length ?? 32_768
    const output = Math.max(4_096, Math.floor(context / 8))
    return {
      id: item.id,
      name: title(item.id),
      tools: true,
      vision: item.architecture?.input_modalities.includes("image"),
      context,
      output,
      // Long prompts are slow on one graphics card, so older messages are summed up well before the context is full.
      input: Math.floor((context - output) * 0.7),
      efforts: item.supported_reasoning_efforts?.filter((effort) => efforts.has(effort)),
      reasoningField: "reasoning_content",
      released: Date.UTC(2100, 0, 1) - item.index,
    }
  },
})

export const EloBotPlugin = make(undefined, "10 seconds")
''')
rep("core/src/plugin/provider.ts",
    ('import { GithubCopilotPlugin }', 'import { EloBotPlugin } from "./provider/elobot.js"\nimport { GithubCopilotPlugin }'),
    ('  AmazonBedrockPlugin,\n  AzurePlugin', '  EloBotPlugin,\n  AmazonBedrockPlugin,\n  AzurePlugin'))
rep("core/src/model.ts",
    ('const disableFree = ["1", "true"].includes(process.env.OPENCODE_DISABLE_FREE_MODELS?.toLowerCase() ?? "")',
     '// Nothing leaves this PC until a provider is connected: OpenCode\'s anonymous cloud models are opt-in here.\n'
     '    const disableFree = !["0", "false"].includes(process.env.OPENCODE_DISABLE_FREE_MODELS?.toLowerCase() ?? "")'),
    ('        return (\n          enabled(recent?.model ? { providerID: recent.model.providerID, modelID: recent.model.id } : undefined) ??\n          value.available.find(supportsText)\n        )',
     '        const last = enabled(\n          recent?.model ? { providerID: recent.model.providerID, modelID: recent.model.id } : undefined,\n        )\n'
     '        // Between EloBot\'s own models, the one already loaded wins over the last one used.\n'
     '        if (last && last.providerID !== "elobot") return last\n'
     '        return (\n          value.available.find((model) => model.providerID === "elobot" && supportsText(model)) ??\n          last ??\n          value.available.find(supportsText)\n        )'))
rep("core/src/plugin/provider/opencode.ts",
    ('const disableFree = ["1", "true"].includes(process.env.OPENCODE_DISABLE_FREE_MODELS?.toLowerCase() ?? "")',
     'const disableFree = !["0", "false"].includes(process.env.OPENCODE_DISABLE_FREE_MODELS?.toLowerCase() ?? "")'))
rep("tui/src/context/local.tsx",
    ('        for (const item of preferences.recent) {\n          if (isModelValid(item)) {\n            return item\n          }\n        }\n',
     '        // Between EloBot\'s own models, the one already loaded (listed first) wins over the last one picked.\n'
     '        const last = preferences.recent.find(isModelValid)\n'
     '        const running = models()?.find((item) => item.providerID === "elobot")\n'
     '        if (last && (last.providerID !== "elobot" || !running)) return last\n'
     '        if (running) return { providerID: running.providerID, modelID: running.id }\n'))

# ---------------------------------------------------------------- rien ne sort du PC sans l'avoir demandé ; les mises à jour viennent d'EloBot
rep("cli/src/server-process.ts",
    ('fetch: !truthy(process.env.OPENCODE_DISABLE_MODELS_FETCH),',
     '// The catalog of cloud models is the one bundled with this build; OPENCODE_DISABLE_MODELS_FETCH=0 refreshes it online.\n'
     '            fetch: ["0", "false"].includes(process.env.OPENCODE_DISABLE_MODELS_FETCH ?? ""),'))
