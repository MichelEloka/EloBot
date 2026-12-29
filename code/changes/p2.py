import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).parent))
from lib import *

# ---------------------------------------------------------------- les mises à jour viennent d'EloBot, jamais du site d'OpenCode
rep("cli/src/services/updater.ts",
    ('  const inspect = Effect.fnUntraced(function* () {\n    if (OPENCODE_LOCAL || ["1", "true"].includes(process.env.OPENCODE_DISABLE_AUTOUPDATE?.toLowerCase() ?? "")) {\n',
     '  const inspect = Effect.fnUntraced(function* () {\n    // An official release would replace EloBot Code with plain OpenCode: this build is updated with EloBot.\n'
     '    if (BY_ELOBOT) return undefined\n    if (OPENCODE_LOCAL || ["1", "true"].includes(process.env.OPENCODE_DISABLE_AUTOUPDATE?.toLowerCase() ?? "")) {\n'),
    ('  const check = Effect.fn("cli.updater.check")(function* () {\n',
     '  const check = Effect.fn("cli.updater.check")(function* () {\n    if (BY_ELOBOT) return { type: "unavailable" as const, message: BY_ELOBOT }\n'),
    ('const wingetPackage = ', '/** EloBot Code is built and updated with EloBot. */\nexport const BY_ELOBOT: string = "EloBot Code is updated together with EloBot."\n\nconst wingetPackage = '))
rep("cli/src/commands/handlers/upgrade.ts",
    ('      intro("Upgrade")\n', '      if (Updater.BY_ELOBOT) return void process.stdout.write(Updater.BY_ELOBOT + "\\n")\n      intro("Upgrade")\n'))
rep("cli/src/commands/handlers/uninstall.ts",
    ('  Effect.fn("cli.uninstall")(function* (input) {\n    intro("Uninstall OpenCode")\n',
     '  Effect.fn("cli.uninstall")(function* (input) {\n    if (Updater.BY_ELOBOT)\n      return void process.stdout.write("EloBot Code is part of EloBot: delete its folder data/code to remove its sessions and settings.\\n")\n    intro("Uninstall OpenCode")\n'))

# ---------------------------------------------------------------- le thème bleu, par défaut
new("tui/src/theme/assets/v2/elobot.json", (HERE / "elobot-theme.json").read_text(encoding="utf-8"))
rep("tui/src/theme/index.ts",
    ('import opencode from "./assets/v2/opencode.json" with { type: "json" }\n', 'import opencode from "./assets/v2/opencode.json" with { type: "json" }\nimport elobot from "./assets/v2/elobot.json" with { type: "json" }\n'),
    ('let opencodeTheme: BothModes | undefined\n', 'let opencodeTheme: BothModes | undefined\nlet elobotTheme: BothModes | undefined\n'),
    ('/** The default "opencode" theme. */', '/** EloBot\'s blue theme, the default here. */\nexport function getEloBotTheme() {\n  elobotTheme ??= parseThemeDocument(elobot, "elobot") as BothModes\n  return elobotTheme\n}\n\n/** OpenCode\'s own theme. */'),
    ('    opencode: getOpenCodeTheme(),\n', '    elobot: getEloBotTheme(),\n    opencode: getOpenCodeTheme(),\n'),
    ('themes.system ?? themes.opencode', 'themes.system ?? themes.elobot'))
rep("tui/src/context/theme.tsx",
    ('  active: "opencode",', '  active: "elobot",'),
    ('config.theme?.name || "opencode"', 'config.theme?.name || "elobot"'),
    ('const theme = name || "opencode"', 'const theme = name || "elobot"'),
    ('setStore("active", "opencode")', 'setStore("active", "elobot")', 2),
    ('sources[active] ? active : "opencode"', 'sources[active] ? active : "elobot"'),
    ('if (name === "opencode") throw error', 'if (name === "elobot") throw error'),
    ('loadTheme(sources.opencode, "opencode"', 'loadTheme(sources.elobot, "elobot"'))
rep("tui/src/mini/theme.ts", ('config?.name ?? "opencode"', 'config?.name ?? "elobot"'), ('getOpenCodeTheme', 'getEloBotTheme', (R / "tui/src/mini/theme.ts").read_text(encoding="utf-8").count("getOpenCodeTheme")))
rep("tui/src/component/dialog-config.tsx", ('    default: "opencode",\n    keywords: ["color scheme"', '    default: "elobot",\n    keywords: ["color scheme"'))

# ---------------------------------------------------------------- le logo
rep("tui/src/logo.ts",
    ('left: ["                   ", "█▀▀█ █▀▀█ █▀▀█ █▀▀▄", "█__█ █__█ █^^^ █__█", "▀▀▀▀ █▀▀▀ ▀▀▀▀ ▀~~▀"]', 'left: ["              ", "█▀▀▀ █    █▀▀█", "█^^^ █    █__█", "▀▀▀▀ ▀▀▀▀ ▀▀▀▀"]'),
    ('right: ["             ▄     ", "█▀▀▀ █▀▀█ █▀▀█ █▀▀█", "█___ █__█ █__█ █^^^", "▀▀▀▀ ▀▀▀▀ ▀▀▀▀ ▀▀▀▀"]', 'right: ["▄             ", "█▀▀█ █▀▀█ ▀██▀", "█__█ █__█  ██ ", "▀▀▀▀ ▀▀▀▀  ▀▀ "]'),
    ('export const go = {', '/** The robot\'s head, for places too small for the name. */\nexport const go = {'),
    ('left: ["    ", "█▀▀▀", "█_^█", "▀▀▀▀"]', 'left: ["  ▄▄", "█▀▀▀", "█ █ ", "▀▀▀▀"]'),
    ('right: ["    ", "█▀▀█", "█__█", "▀▀▀▀"]', 'right: ["▄▄  ", "▀▀▀█", " █ █", "▀▀▀▀"]'))
new("tui/src/component/mascot.ts", (HERE / "mascot.ts").read_text(encoding="utf-8"))
new("tui/src/component/mascot-view.tsx", (HERE / "mascot-view.tsx").read_text(encoding="utf-8"))
rep("tui/src/routes/home.tsx", ('import { Logo } from "../component/logo"', 'import { HomeLogo } from "../component/mascot-view"'), ('          <Logo />\n', '          <HomeLogo />\n'))
rep("tui/src/app.tsx",
    ('      backgroundColor={theme.background.base}\n      onMouseDown={(evt) => {\n        if (copyOnSelectEnabled()) return\n',
     '      backgroundColor={theme.background.base}\n      onMouseMove={(evt) => watchMouse(evt.x, evt.y)}\n      onMouseDown={(evt) => {\n        if (copyOnSelectEnabled()) return\n'),
    ('import { DialogConfig }', 'import { watchMouse } from "./component/mascot"\nimport { DialogConfig }'),
    ('setTerminalTitle(renderer, "OpenCode")', 'setTerminalTitle(renderer, "EloBot Code")', 2),
    ('`OC | ${', '`EloBot | ${', 2))
rep("tui/src/feature-plugins/sidebar/footer.tsx",
    ('import { FilePath } from "../../ui/file-path"\n', 'import { FilePath } from "../../ui/file-path"\nimport { SessionFace } from "../../component/mascot-view"\n'),
    ('      <SidebarOnboarding context={props.context} sessionID={props.sessionID} />\n',
     '      <SidebarOnboarding context={props.context} sessionID={props.sessionID} />\n      <SessionFace busy={props.context.data.session.status(props.sessionID) === "running"} />\n'),
    ('OpenCode includes free models so you can start immediately.', 'EloBot runs the models of this PC. Start it with `elobot start`.'))
rep("tui/src/feature-plugins/home/footer.tsx", ('{props.context.app.version}</text>', 'EloBot Code {props.context.app.version}</text>'))

# ---------------------------------------------------------------- ce que lit le modèle : il est dans EloBot Code
for f in ["core/src/session/runner/prompt/system.txt", *(f"core/src/plugin/system-prompt/{n}.txt" for n in ("gpt-6.2", "gpt-astra-6.3", "gpt-astra", "gpt"))]:
    rep(f, ("running in OpenCode, a coding agent harness.", "running in EloBot Code, a coding agent harness built on OpenCode."))
rep("core/src/plugin/system-prompt/trinity.txt", ("You are opencode, an", "You are EloBot Code, an"))
rep("core/src/plugin/command/initialize.txt", ("help future OpenCode sessions", "help future coding sessions") if False else ("helps future OpenCode sessions", "helps future EloBot Code sessions"),
    ("- repo-local OpenCode config such as `opencode.json`", "- repo-local config such as `elobot.json` or `opencode.json`"))
rep("core/src/plugin/skill/opencode.md",
    ("# OpenCode\n\nThis is an index of core OpenCode concepts.",
     "# EloBot Code\n\nEloBot Code is EloBot's own coding harness: OpenCode 2 under the hood, running the models installed on this PC.\n"
     "OpenCode's documentation applies to it, with these differences:\n\n"
     "- The command is `elobot code` wherever the documentation says `opencode` (`elobot code run`, `elobot code mcp add`…).\n"
     "- Its settings are `elobot.json(c)` and `.elobot/`. Projects' `opencode.json(c)` and `.opencode/` are read too; EloBot's win.\n"
     "- Its global settings, sessions and logs are in EloBot's own folder, `data/code/` (`elobot code debug paths` lists them),\n"
     "  not in `~/.config/opencode` or `~/.local/share/opencode`.\n"
     "- The provider `elobot` lists the local models. `elobot models` and `elobot install` manage them, `elobot start` starts the engine.\n"
     "- It is updated with EloBot. OpenCode's cloud models appear only after `/connect`.\n\n"
     "This is an index of core OpenCode concepts."),
    ("opencode mcp ", "elobot code mcp ", 3), ("opencode service ", "elobot code service ", 3), ("opencode api", "elobot code api", 5),
    ("`opencode --standalone`", "`elobot code --standalone`"), ("in\n`~/.config/opencode/cli.json` (or `$XDG_CONFIG_HOME/opencode/cli.json`)", "") if False else ("`~/.config/opencode/cli.json` (or `$XDG_CONFIG_HOME/opencode/cli.json`)", "`data/code/config/cli.json`"),
    ("`~/.config/opencode/opencode.json(c)`", "`data/code/config/elobot.json(c)`"), ("`~/.local/share/opencode/log/opencode.log`", "`data/code/data/log/`"))
rep("core/src/plugin/skill.ts",
    ('"Use this skill for any question about OpenCode itself, including', '"Use this skill for any question about EloBot Code (this harness, built on OpenCode) itself, including'),
    ('Skill.Name.make("OpenCode")', 'Skill.Name.make("EloBot Code")'))
rep("core/src/tool/plugin/opencode.ts", ("Tools for managing OpenCode itself,", "Tools for managing EloBot Code itself,"))
rep("core/src/tool/plugin/websearch.ts", ('"Allow OpenCode to search the web', '"Allow EloBot Code to search the web'))

# ---------------------------------------------------------------- la commande
rep("cli/script/build.ts", ("""OPENCODE_CLI_NAME: "'opencode'",""", """OPENCODE_CLI_NAME: "'elobot code'","""), ('const binary = "opencode"\n', 'const binary = "elobot-code"\n'))
