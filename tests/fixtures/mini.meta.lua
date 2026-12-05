-- A small made-up stub file so the tests don't depend on the installed Hyprland.
---@meta

---@alias HL.EventName
---| "window.open"
---| "window.close"

---@alias HL.ConfigKey
---| "general.gaps_in"
---| "general.col.active_border"
---| "decoration.rounding"
---| "decoration.blur.size"
---| "debug.vfr"
---| "misc.disable_hyprland_logo"

---@class HL.BindOptions
---@field locked? boolean
---@field repeating? boolean
local __HL_BindOptions = {}

---@class HL.WindowRuleSpec
---@field match? table<string, string|number|boolean>
local __HL_WindowRuleSpec = {}

---@class HL.API
---@field bind fun(keys: string, dispatcher: HL.Dispatcher|function, opts?: HL.BindOptions): HL.Keybind
---@field config fun(config: HL.ConfigOpt): nil
---@field get_config fun(key: HL.ConfigKey|string): any, string?
---@field window_rule fun(spec: HL.WindowRuleSpec): HL.WindowRule
---@field dsp HL.DspNamespace
---@field plugin HL.PluginNamespace
local __HL_API = {}

---@class HL.DspNamespace
---@field exec_cmd fun(cmd: string): HL.Dispatcher
---@field focus fun(...): HL.Dispatcher
---@field window HL.DspWindowNamespace
local __HL_DspNamespace = {}

---@class HL.DspWindowNamespace
---@field close fun(...): HL.Dispatcher
---@field float fun(...): HL.Dispatcher
local __HL_DspWindowNamespace = {}

---@class HL.PluginNamespace
---@field [string] any
local __HL_PluginNamespace = {}

---@param event HL.EventName
function __HL_API.on(event, cb) end

---@type HL.API
hl = {}
